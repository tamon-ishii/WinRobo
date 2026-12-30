"""Extensible scheduler engine with single-flight execution queue and concurrency policies."""

from __future__ import annotations

import queue
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from winrobo.core.runner import ScriptProcessRunner, ScriptRunResult
from winrobo.scheduler.store import JobRecord, RunHistoryRecord, ScriptRecord, WorkspaceStore
from winrobo.scheduler.trigger import (
    BaseTrigger,
    TriggerEvent,
    TriggerRegistry,
    create_default_trigger_registry,
)

ScriptExecutor = Callable[[ScriptRecord, Callable[[str], None] | None], ScriptRunResult]


class SchedulerEngine:
    """Manages trigger lifecycles and executes triggered scripts without UI contention."""

    def __init__(
        self,
        store: WorkspaceStore,
        *,
        registry: TriggerRegistry | None = None,
        executor: ScriptExecutor | None = None,
        entry_script: Path | None = None,
        on_log: Callable[[str], None] | None = None,
        on_history: Callable[[RunHistoryRecord], None] | None = None,
    ) -> None:
        self.store = store
        self.registry = registry or create_default_trigger_registry()
        self._runner = ScriptProcessRunner(entry_script=entry_script, data_dir=store.data_dir)
        self._custom_executor = executor is not None
        self._executor = executor or self._default_execute
        self._on_log = on_log
        self._on_history = on_history

        self._triggers: dict[str, BaseTrigger] = {}
        self._lock = threading.Lock()
        self._exec_lock = threading.Lock()
        self._queue: queue.Queue[tuple[JobRecord, TriggerEvent] | None] = queue.Queue()
        self._worker: threading.Thread | None = None
        self._running = False
        self._paused = False
        self._busy = False

    def _default_execute(
        self, script: ScriptRecord, log_cb: Callable[[str], None] | None
    ) -> ScriptRunResult:
        return self._runner.run_code(script.code, log_callback=log_cb)

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def is_busy(self) -> bool:
        with self._lock:
            return self._busy

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._running = True
            self._paused = False
            self._worker = threading.Thread(target=self._worker_loop, daemon=True)
            self._worker.start()
        self.reload_jobs()

    def stop(self) -> None:
        self._stop_all_triggers()
        with self._lock:
            if not self._running:
                return
            self._running = False
            self._queue.put(None)
            worker = self._worker
            self._worker = None
        self._runner.cancel()
        if worker is not None:
            worker.join(timeout=3.0)

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    def cancel_current(self) -> None:
        self._runner.cancel()

    def run_manual(
        self,
        code: str,
        *,
        script_id: str | None = None,
        script_name: str = "Untitled",
        log_callback: Callable[[str], None] | None = None,
        timeout_seconds: float = 0.0,
    ) -> ScriptRunResult:
        """Execute a script manually with the same single-flight lock and history recording as scheduled jobs."""
        started_at = datetime.now(timezone.utc).isoformat()
        with self._exec_lock:
            with self._lock:
                self._busy = True
            try:
                res = self._runner.run_code(
                    code,
                    log_callback=log_callback or self._on_log,
                    timeout_seconds=timeout_seconds,
                )
            finally:
                with self._lock:
                    self._busy = False

        rec = RunHistoryRecord(
            id=uuid.uuid4().hex[:10],
            job_id=None,
            script_id=script_id,
            script_name=script_name or "Untitled",
            trigger_type="manual",
            started_at=started_at,
            finished_at=datetime.now(timezone.utc).isoformat(),
            success=res.success,
            cancelled=res.cancelled,
            exit_code=res.exit_code,
            error=res.error,
            stdout=res.stdout,
            stderr=res.stderr,
        )
        self.store.append_history(rec)
        if self._on_history:
            self._on_history(rec)
        return res

    def run_job_now(self, job_id: str) -> RunHistoryRecord | None:
        """Immediately execute a saved job once (for testing from GUI/CLI)."""
        job = next((j for j in self.store.list_jobs() if j.id == job_id), None)
        if job is None:
            return None
        ev = TriggerEvent(job_id=job.id, trigger_type="manual_test")
        return self._execute_job(job, ev)

    def _stop_all_triggers(self) -> None:
        with self._lock:
            triggers = list(self._triggers.values())
            self._triggers.clear()
        for trig in triggers:
            try:
                trig.stop()
            except Exception:
                pass

    def reload_jobs(self) -> None:
        self._stop_all_triggers()
        if not self._running:
            return
        for job in self.store.list_jobs():
            if not job.enabled:
                continue
            try:
                trig = self.registry.create(job.id, job.trigger_type, job.trigger_config)
                trig.start(self._on_trigger_fired)
                with self._lock:
                    self._triggers[job.id] = trig
            except Exception as exc:
                if self._on_log:
                    self._on_log(f"[scheduler] Failed to start trigger for {job.name}: {exc}")

    def next_run_time(self, job_id: str) -> datetime | None:
        with self._lock:
            trig = self._triggers.get(job_id)
        return trig.next_run_time() if trig is not None else None

    def get_trigger(self, job_id: str) -> BaseTrigger | None:
        with self._lock:
            return self._triggers.get(job_id)

    def _on_trigger_fired(self, event: TriggerEvent) -> None:
        if self._paused or not self._running:
            return
        jobs = {j.id: j for j in self.store.list_jobs()}
        job = jobs.get(event.job_id)
        if job is None or not job.enabled:
            return

        with self._lock:
            currently_busy = self._busy

        if currently_busy and job.concurrency_policy == "skip":
            script = self.store.get_script(job.script_id)
            now = datetime.now(timezone.utc).isoformat()
            rec = RunHistoryRecord(
                id=uuid.uuid4().hex[:10],
                job_id=job.id,
                script_id=job.script_id,
                script_name=script.name if script else job.script_id,
                trigger_type=event.trigger_type,
                started_at=now,
                finished_at=now,
                success=False,
                cancelled=False,
                skipped=True,
                error="Skipped due to active script execution (concurrency_policy=skip)",
            )
            self.store.append_history(rec)
            if self._on_history:
                self._on_history(rec)
            if self._on_log:
                self._on_log(f"[scheduler] Skipped job '{job.name}' (already busy)")
            return

        self._queue.put((job, event))

    def _worker_loop(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                self._queue.task_done()
                break
            job, event = item
            try:
                self._execute_job(job, event)
            finally:
                self._queue.task_done()

    def _execute_job(self, job: JobRecord, event: TriggerEvent) -> RunHistoryRecord:
        script = self.store.get_script(job.script_id)
        started_at = datetime.now(timezone.utc).isoformat()
        if script is None:
            rec = RunHistoryRecord(
                id=uuid.uuid4().hex[:10],
                job_id=job.id,
                script_id=job.script_id,
                script_name="<missing>",
                trigger_type=event.trigger_type,
                started_at=started_at,
                finished_at=datetime.now(timezone.utc).isoformat(),
                success=False,
                cancelled=False,
                error=f"Script {job.script_id!r} not found",
            )
            self.store.append_history(rec)
            if self._on_history:
                self._on_history(rec)
            return rec

        with self._exec_lock:
            with self._lock:
                self._busy = True
            try:
                if self._on_log:
                    self._on_log(f"[scheduler] Running '{script.name}' (trigger={event.trigger_type})")
                if self._custom_executor:
                    res = self._executor(script, self._on_log)
                else:
                    res = self._runner.run_code(
                        script.code,
                        log_callback=self._on_log,
                        timeout_seconds=job.timeout_seconds,
                    )
                rec = RunHistoryRecord(
                    id=uuid.uuid4().hex[:10],
                    job_id=job.id,
                    script_id=script.id,
                    script_name=script.name,
                    trigger_type=event.trigger_type,
                    started_at=started_at,
                    finished_at=datetime.now(timezone.utc).isoformat(),
                    success=res.success,
                    cancelled=res.cancelled,
                    exit_code=res.exit_code,
                    error=res.error,
                    stdout=res.stdout,
                    stderr=res.stderr,
                )
                self.store.append_history(rec)
                if self._on_history:
                    self._on_history(rec)
                return rec
            finally:
                with self._lock:
                    self._busy = False
