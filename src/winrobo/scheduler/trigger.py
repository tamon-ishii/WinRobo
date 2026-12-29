"""Extensible trigger abstraction and registry for future condition triggers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable


@dataclass(frozen=True)
class TriggerEvent:
    job_id: str
    trigger_type: str
    fired_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    payload: dict[str, Any] = field(default_factory=dict)


TriggerCallback = Callable[[TriggerEvent], None]


class BaseTrigger(ABC):
    """Abstract base class for all WinRobo triggers (time, window, file, hotkey, screen, ...)."""

    trigger_type: str = "base"

    def __init__(self, job_id: str, config: dict[str, Any]) -> None:
        self.job_id = job_id
        self.config = dict(config)
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    @abstractmethod
    def start(self, callback: TriggerCallback) -> None:
        """Start monitoring/scheduling and invoke `callback` when triggered."""

    @abstractmethod
    def stop(self) -> None:
        """Stop monitoring/scheduling and release resources."""

    def next_run_time(self) -> datetime | None:
        """Return next scheduled fire time if applicable (None for event-driven triggers)."""
        return None

    def describe(self) -> str:
        """Return a human-readable summary of this trigger configuration."""
        return f"{self.trigger_type}: {self.config}"


class TriggerRegistry:
    """Registry mapping `trigger_type` strings to BaseTrigger subclasses."""

    def __init__(self) -> None:
        self._registry: dict[str, type[BaseTrigger]] = {}

    def register(self, trigger_type: str, trigger_cls: type[BaseTrigger]) -> None:
        self._registry[trigger_type.strip().lower()] = trigger_cls

    def create(self, job_id: str, trigger_type: str, config: dict[str, Any]) -> BaseTrigger:
        key = trigger_type.strip().lower()
        cls = self._registry.get(key)
        if cls is None:
            raise ValueError(f"Unknown trigger type: {trigger_type!r}")
        return cls(job_id=job_id, config=config)

    def available_types(self) -> list[str]:
        return sorted(self._registry.keys())


def create_default_trigger_registry() -> TriggerRegistry:
    from winrobo.scheduler.triggers.file_trigger import FileTrigger
    from winrobo.scheduler.triggers.hotkey_trigger import HotkeyTrigger
    from winrobo.scheduler.triggers.time_trigger import TimeTrigger
    from winrobo.scheduler.triggers.window_trigger import WindowTrigger

    reg = TriggerRegistry()
    reg.register("time", TimeTrigger)
    reg.register("window", WindowTrigger)
    reg.register("file", FileTrigger)
    reg.register("hotkey", HotkeyTrigger)
    return reg
