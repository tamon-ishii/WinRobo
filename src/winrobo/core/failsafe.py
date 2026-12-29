"""Global emergency stop hotkey (Ctrl+Alt+Esc) and corner mouse failsafe."""

from __future__ import annotations

import ctypes
import threading
from typing import Any, Callable


def is_cursor_in_failsafe_corner(margin: int = 2) -> bool:
    """Return True if the Windows mouse cursor is at the top-left failsafe corner (<= margin)."""
    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    pt = POINT()
    try:
        ok = ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))  # type: ignore[attr-defined]
        if ok:
            return int(pt.x) <= margin and int(pt.y) <= margin
    except Exception:
        pass
    return False


class GlobalEmergencyStop:
    """Listens for a global emergency stop hotkey (default: Ctrl+Alt+Esc) to abort automation."""

    def __init__(
        self,
        callback: Callable[[], None],
        *,
        hotkey: str = "<ctrl>+<alt>+<esc>",
    ) -> None:
        self._callback = callback
        self.hotkey = hotkey
        self._listener: Any = None
        self._lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._listener is not None

    def trigger(self) -> None:
        """Programmatically invoke the emergency stop callback (also used by tests)."""
        self._callback()

    def start(self) -> None:
        with self._lock:
            if self._listener is not None:
                return
            try:
                from winrobo.core.win32_hooks import Win32GlobalHotkeyListener

                self._listener = Win32GlobalHotkeyListener(self.hotkey, self._callback)
                self._listener.start()
            except Exception:
                self._listener = None

    def stop(self) -> None:
        with self._lock:
            listener = self._listener
            self._listener = None
        if listener is not None:
            try:
                listener.stop()
            except Exception:
                pass
