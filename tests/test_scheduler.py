import threading
import time
from pathlib import Path

from winrobo.core.runner import ScriptRunResult
from winrobo.scheduler.engine import SchedulerEngine
from winrobo.scheduler.store import JobRecord, ScriptRecord, WorkspaceStore
from winrobo.scheduler.trigger import (
    BaseTrigger,
    TriggerCallback,
    TriggerEvent,
    create_default_trigger_registry,
)


class CustomConditionTrigger(BaseTrigger):
    """Test double demonstrating future condition-trigger extensibility."""

    trigger_type = "custom_condition"

    def __init__(self, job_id: str, config: dict) -> None:
        super().__init__(job_id, config)
        self._cb: TriggerCallback | None = None

    def start(self, callback: TriggerCallback) -> None:
        self._cb = callback
        self._running = True

    def stop(self) -> None:
        self._running = False
        self._cb = None

    def simulate_fire(self) -> None:
        if self._cb is not None:
            self._cb(TriggerEvent(job_id=self.job_id, trigger_type=self.trigger_type))


def test_time_trigger_fires_and_disabled_does_not(tmp_path: Path) -> None:
    store = WorkspaceStore(tmp_path)
    s1 = store.save_script("Ping", "print('ping')")
    store.save_job(
        JobRecord(
            id="j_enabled",
            name="FastInterval",
            script_id=s1.id,
            enabled=True,
            trigger_type="time",
            trigger_config={"schedule_kind": "interval", "seconds": 0.15},
        )
    )
    store.save_job(
        JobRecord(
            id="j_disabled",
            name="DisabledInterval",
            script_id=s1.id,
            enabled=False,
            trigger_type="time",
            trigger_config={"schedule_kind": "interval", "seconds": 0.1},
        )
    )

    fired_jobs: list[str] = []
    done = threading.Event()

    def fake_exec(script: ScriptRecord, _log):
        fired_jobs.append(script.name)
        done.set()
        return ScriptRunResult(True, False, 0, "ok", "")

    engine = SchedulerEngine(store, executor=fake_exec)
    engine.start()
    try:
        assert engine.next_run_time("j_enabled") is not None
        assert engine.next_run_time("j_disabled") is None
        assert done.wait(timeout=2.0)
        assert "Ping" in fired_jobs
    finally:
        engine.stop()

    history = store.list_history()
    assert any(h.job_id == "j_enabled" and h.success for h in history)
    assert not any(h.job_id == "j_disabled" for h in history)


def test_custom_trigger_extensibility_and_concurrency_policies(tmp_path: Path) -> None:
    store = WorkspaceStore(tmp_path)
    s1 = store.save_script("JobA", "pass")
    s2 = store.save_script("JobB", "pass")

    store.save_job(
        JobRecord(
            id="ja",
            name="CustomA",
            script_id=s1.id,
            enabled=True,
            trigger_type="custom_condition",
            trigger_config={"rule": "window_appeared"},
            concurrency_policy="queue",
        )
    )
    store.save_job(
        JobRecord(
            id="jb",
            name="CustomB",
            script_id=s2.id,
            enabled=True,
            trigger_type="custom_condition",
            trigger_config={"rule": "file_created"},
            concurrency_policy="skip",
        )
    )

    reg = create_default_trigger_registry()
    reg.register("custom_condition", CustomConditionTrigger)

    started_a = threading.Event()
    release_a = threading.Event()
    executed: list[str] = []

    def fake_exec(script: ScriptRecord, _log):
        executed.append(script.name)
        if script.name == "JobA":
            started_a.set()
            release_a.wait(timeout=2.0)
        return ScriptRunResult(True, False, 0, "", "")

    engine = SchedulerEngine(store, registry=reg, executor=fake_exec)
    engine.start()
    try:
        trig_a = engine.get_trigger("ja")
        trig_b = engine.get_trigger("jb")
        assert isinstance(trig_a, CustomConditionTrigger)
        assert isinstance(trig_b, CustomConditionTrigger)

        # Fire A and wait until it's actively running
        trig_a.simulate_fire()
        assert started_a.wait(timeout=2.0)

        # While A is busy: fire B (skip policy) and A again (queue policy)
        trig_b.simulate_fire()
        trig_a.simulate_fire()
        time.sleep(0.05)
        release_a.set()
        time.sleep(0.25)
    finally:
        engine.stop()

    history = store.list_history()
    assert any(h.job_id == "jb" and h.skipped is True for h in history)
    assert executed.count("JobA") == 2
    assert "JobB" not in executed


def test_queue_rechecks_jobs_and_survives_executor_failure(tmp_path: Path) -> None:
    store = WorkspaceStore(tmp_path)
    registry = create_default_trigger_registry()
    registry.register("custom_condition", CustomConditionTrigger)
    names = ["first", "disabled", "deleted", "edited", "last"]
    jobs = {}
    for name in names:
        script = store.save_script(name, "pass")
        jobs[name] = store.save_job(JobRecord(name, name, script.id, trigger_type="custom_condition"))

    started = threading.Event()
    release = threading.Event()
    done = threading.Event()
    calls = []

    def execute(script, log):
        calls.append(script.name)
        if script.name == "first":
            started.set()
            release.wait(timeout=5)
            raise RuntimeError("executor failed")
        return ScriptRunResult(True, False, 0, "", "")

    def observe(record):
        if record.job_id == "first":
            raise ValueError("callback failed")
        if record.job_id == "last":
            done.set()

    engine = SchedulerEngine(store, registry=registry, executor=execute, on_history=observe)
    engine.start()
    try:
        for name in names:
            trigger = engine.get_trigger(name)
            assert isinstance(trigger, CustomConditionTrigger)
            trigger.simulate_fire()
            if name == "first":
                assert started.wait(timeout=2)
        jobs["disabled"].enabled = False
        store.save_job(jobs["disabled"])
        store.delete_job("deleted")
        jobs["edited"].timeout_seconds = 42
        store.save_job(jobs["edited"])
        release.set()
        assert done.wait(timeout=3)
    finally:
        release.set()
        engine.stop()

    records = store.list_history()
    assert len(records) == len(names)
    assert calls == ["first", "last"]
    assert {r.job_id for r in records if r.skipped} == {"disabled", "deleted", "edited"}
    assert any(r.job_id == "first" and not r.success and "executor failed" in r.error for r in records)
    assert any(r.job_id == "last" and r.success for r in records)
    assert not engine.is_busy


def test_emergency_stop_invalidates_pending_even_after_resume(tmp_path: Path):
    store = WorkspaceStore(tmp_path)
    script = store.save_script("Pending", "pass")
    registry = create_default_trigger_registry()
    registry.register("custom_condition", CustomConditionTrigger)
    store.save_job(JobRecord("job", "Job", script.id, trigger_type="custom_condition"))
    started, release, skipped = threading.Event(), threading.Event(), threading.Event()
    calls = []

    def execute(script, log):
        calls.append(script.id)
        started.set()
        release.wait(timeout=3)
        return ScriptRunResult(True, False, 0, "", "")

    def observe(record):
        if record.skipped and record.error == "Emergency stop":
            skipped.set()

    engine = SchedulerEngine(store, registry=registry, executor=execute, on_history=observe)
    engine.start()
    try:
        trigger = engine.get_trigger("job")
        assert isinstance(trigger, CustomConditionTrigger)
        trigger.simulate_fire()
        assert started.wait(timeout=2)
        trigger.simulate_fire()
        engine.emergency_stop()
        assert engine.is_paused
        engine.resume()
        release.set()
        assert skipped.wait(timeout=2)
        assert calls == [script.id]
    finally:
        release.set()
        engine.stop()
