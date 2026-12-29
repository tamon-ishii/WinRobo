"""Time-based trigger supporting cron, interval, and one-shot date schedules."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

from winrobo.scheduler.trigger import BaseTrigger, TriggerCallback, TriggerEvent


class TimeTrigger(BaseTrigger):
    """Time-based trigger backed by APScheduler."""

    trigger_type = "time"

    def __init__(self, job_id: str, config: dict[str, Any]) -> None:
        super().__init__(job_id, config)
        self._scheduler: BackgroundScheduler | None = None
        self._aps_job_id = f"winrobo_time_{job_id}"

    def _build_aps_trigger(self) -> Any:
        kind = str(self.config.get("schedule_kind", "cron")).strip().lower()
        if kind == "cron":
            expr = str(self.config.get("cron", "")).strip()
            if expr:
                return CronTrigger.from_crontab(expr)
            hour = self.config.get("hour", 9)
            minute = self.config.get("minute", 0)
            day_of_week = self.config.get("day_of_week", "*")
            return CronTrigger(hour=hour, minute=minute, day_of_week=day_of_week)

        if kind == "interval":
            seconds = float(self.config.get("seconds", 0) or 0)
            minutes = float(self.config.get("minutes", 0) or 0)
            hours = float(self.config.get("hours", 0) or 0)
            total_sec = seconds + minutes * 60 + hours * 3600
            if total_sec <= 0:
                total_sec = 60.0
            return IntervalTrigger(seconds=total_sec)

        if kind == "date":
            run_at = self.config.get("run_at")
            if isinstance(run_at, str):
                run_dt = datetime.fromisoformat(run_at)
            elif isinstance(run_at, datetime):
                run_dt = run_at
            else:
                raise ValueError("date schedule requires 'run_at' ISO datetime")
            return DateTrigger(run_date=run_dt)

        raise ValueError(f"Unsupported schedule_kind: {kind!r}")

    def start(self, callback: TriggerCallback) -> None:
        if self._running:
            return
        aps_trigger = self._build_aps_trigger()
        self._scheduler = BackgroundScheduler(daemon=True)

        def _fire() -> None:
            callback(TriggerEvent(job_id=self.job_id, trigger_type=self.trigger_type))

        self._scheduler.add_job(_fire, trigger=aps_trigger, id=self._aps_job_id, replace_existing=True)
        self._scheduler.start()
        self._running = True

    def stop(self) -> None:
        if self._scheduler is not None:
            try:
                self._scheduler.shutdown(wait=False)
            except Exception:
                pass
            self._scheduler = None
        self._running = False

    def next_run_time(self) -> datetime | None:
        if self._scheduler is not None:
            job = self._scheduler.get_job(self._aps_job_id)
            if job is not None:
                return job.next_run_time
        return None

    def describe(self) -> str:
        kind = str(self.config.get("schedule_kind", "cron")).lower()
        if kind == "cron":
            if self.config.get("cron"):
                return f"Cron: {self.config['cron']}"
            h = self.config.get("hour", 9)
            m = self.config.get("minute", 0)
            dow = self.config.get("day_of_week", "*")
            return f"毎日/定時 {int(h):02d}:{int(m):02d} (曜日: {dow})"
        if kind == "interval":
            sec = self.config.get("seconds", 0)
            mins = self.config.get("minutes", 0)
            hrs = self.config.get("hours", 0)
            parts = []
            if hrs:
                parts.append(f"{hrs}時間")
            if mins:
                parts.append(f"{mins}分")
            if sec:
                parts.append(f"{sec}秒")
            return f"間隔: {' '.join(parts) or '60秒'}ごと"
        if kind == "date":
            return f"1回限り: {self.config.get('run_at', '')}"
        return super().describe()
