"""Global hotkey condition trigger."""

from __future__ import annotations

from typing import Any

from winrobo.scheduler.trigger import BaseTrigger, TriggerCallback, TriggerEvent


class HotkeyTrigger(BaseTrigger):
    """Fires when a configured global hotkey (e.g. '<ctrl>+<alt>+1') is pressed."""

    trigger_type = "hotkey"

    def __init__(self, job_id: str, config: dict[str, Any]) -> None:
        super().__init__(job_id, config)
        self._listener: Any = None
        self._callback: TriggerCallback | None = None

    def _fire(self) -> None:
        if self._callback is not None:
            self._callback(
                TriggerEvent(
                    job_id=self.job_id,
                    trigger_type=self.trigger_type,
                    payload={"hotkey": self.config.get("hotkey", "")},
                )
            )

    def simulate_fire(self) -> None:
        """Programmatically fire this hotkey trigger (for testing)."""
        self._fire()

    def start(self, callback: TriggerCallback) -> None:
        if self._running:
            return
        self._callback = callback
        hotkey = str(self.config.get("hotkey", "<ctrl>+<alt>+1")).strip()
        if not hotkey:
            raise ValueError("HotkeyTrigger requires a non-empty 'hotkey' config")
        if self.config.get("attach_hook", True):
            try:
                from winrobo.core.win32_hooks import Win32GlobalHotkeyListener

                self._listener = Win32GlobalHotkeyListener(hotkey, self._fire)
                self._listener.start()
            except Exception:
                self._listener = None
        self._running = True

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
        self._callback = None
        self._running = False

    def describe(self) -> str:
        return f"ホットキー: {self.config.get('hotkey', '')}"
