"""Extensible scheduler engine with single-flight execution queue and concurrency policies."""

from __future__ import annotations

import logging
import queue
import threading
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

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

        self._executor = executor
        self._on_log = on_log
        self._on_history = on_history

        self._triggers: dict[str, BaseTrigger] = {}
        self._lock = threading.Lock()
        self._exec_lock = threading.Lock()
        self._queue: queue.Queue[tuple[JobRecord, TriggerEvent, threading.Event] | None] = queue.Queue()
        self._batch = threading.Event()
        self._worker: threading.Thread | None = None
        self._running = False
        self._paused = False
        self._busy = False

    @contextmanager
    def _execution_slot(self) -> Iterator[None]:
        with self._exec_lock:
            with self._lock:
                self._busy = True
            try:
                yield
            finally:
                with self._lock:
                    self._busy = False

    def _record(self, rec: RunHistoryRecord) -> RunHistoryRecord:
        self.store.append_history(rec)
        if self._on_history:
            try:
                self._on_history(rec)
            except Exception:
                logging.exception("History callback failed for %s", rec.id)
        return rec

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
            self._queue = queue.Queue()
            self._worker = threading.Thread(target=self._worker_loop, args=(self._queue,), daemon=True)
            self._worker.start()
        self.reload_jobs()

    def stop(self) -> None:
        self._stop_all_triggers()
        with self._lock:
            if not self._running:
                return
            self._running = False
            self._batch.set()
            self._batch = threading.Event()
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

    def emergency_stop(self) -> None:
        from winrobo.core.execution_guard import request_stop

        with self._lock:
            self._paused = True
            self._batch.set()
            self._batch = threading.Event()
        try:
            request_stop()
        except OSError:
            logging.exception("Could not signal the Windows session")
        finally:
            self.cancel_current()

    def run_manual(
        self,
        code: str,
        *,
        script_id: str | None = None,
        script_name: str = "Untitled",
        log_callback: Callable[[str], None] | None = None,
        timeout_seconds: float = 0.0,
        cancel_event: threading.Event | None = None,
    ) -> ScriptRunResult:
        """Execute a script manually with the same single-flight lock and history recording as scheduled jobs."""
        with self._execution_slot():
            started_at = datetime.now(UTC).isoformat()
            res = self._runner.run_code(
                code,
                log_callback=log_callback or self._on_log,
                timeout_seconds=timeout_seconds,
                cancel_event=cancel_event,
            )

        rec = RunHistoryRecord(
            id=uuid.uuid4().hex[:10],
            job_id=None,
            script_id=script_id,
            script_name=script_name or "Untitled",
            trigger_type="manual",
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            success=res.success,
            cancelled=res.cancelled,
            exit_code=res.exit_code,
            error=res.error,
            stdout=res.stdout,
            stderr=res.stderr,
        )
        self._record(rec)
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
            if not self._running or self._paused:
                return
            if not self._busy or job.concurrency_policy != "skip":
                self._queue.put((job, event, self._batch))
                return

        self._skip(job, event, "Skipped due to active script execution (concurrency_policy=skip)")

    def _skip(self, job: JobRecord, event: TriggerEvent, reason: str) -> RunHistoryRecord:
        script = self.store.get_script(job.script_id)
        now = datetime.now(UTC).isoformat()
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
            error=reason,
        )
        self._record(rec)
        if self._on_log:
            self._on_log(f"[scheduler] Skipped job '{job.name}' ({reason})")
        return rec

    def _worker_loop(self, pending: queue.Queue[tuple[JobRecord, TriggerEvent, threading.Event] | None]) -> None:
        while True:
            item = pending.get()
            try:
                if item is None:
                    return
                job, event, batch = item
                self._execute_job(job, event, batch=batch)
            except Exception:
                logging.exception("Scheduler could not process queued job")
            finally:
                pending.task_done()

    def _execute_job(
        self, job: JobRecord, event: TriggerEvent, *, batch: threading.Event | None = None
    ) -> RunHistoryRecord:
        with self._execution_slot():
            # Manual tests may intentionally run disabled jobs. Recheck automatic
            # requests only after any competing manual execution has finished.
            if batch is not None:
                if not self._running or self._worker is not threading.current_thread():
                    return self._skip(job, event, "Scheduler stopped")
                if batch.is_set():
                    return self._skip(job, event, "Emergency stop")
                current = next((j for j in self.store.list_jobs() if j.id == job.id), None)
                if current != job or not job.enabled:
                    return self._skip(job, event, "Job disabled, changed or deleted while queued")

            started_at = datetime.now(UTC).isoformat()
            script = self.store.get_script(job.script_id)
            try:
                if script is None:
                    raise LookupError(f"Script {job.script_id!r} not found")
                if self._on_log:
                    self._on_log(f"[scheduler] Running '{script.name}' (trigger={event.trigger_type})")
                if self._executor is not None:
                    res = self._executor(script, self._on_log)
                else:
                    res = self._runner.run_code(
                        script.code,
                        log_callback=self._on_log,
                        timeout_seconds=job.timeout_seconds,
                        cancel_event=batch,
                    )
            except Exception as exc:
                res = ScriptRunResult(False, False, 1, "", "", error=f"{type(exc).__name__}: {exc}")

            rec = RunHistoryRecord(
                id=uuid.uuid4().hex[:10],
                job_id=job.id,
                script_id=job.script_id,
                script_name=script.name if script else "<missing>",
                trigger_type=event.trigger_type,
                started_at=started_at,
                finished_at=datetime.now(UTC).isoformat(),
                success=res.success,
                cancelled=res.cancelled,
                exit_code=res.exit_code,
                error=res.error,
                stdout=res.stdout,
                stderr=res.stderr,
            )
        return self._record(rec)
