"""Global mouse/keyboard action recorder with self-window exclusion."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Literal

from winrobo.recorder.inspector import ElementSnapshot, inspect_point


@dataclass(frozen=True)
class RecordedEvent:
    kind: Literal["click", "right_click", "char", "key"]
    timestamp: float
    window_title: str = ""
    hwnd: int = 0
    element_name: str = ""
    control_type: str = ""
    abs_x: int = 0
    abs_y: int = 0
    rel_x: int = 0
    rel_y: int = 0
    key: str = ""


class ActionRecorder:
    """Captures user mouse clicks and keystrokes while excluding WinRobo's own GUI."""

    def __init__(
        self,
        *,
        excluded_hwnds: set[int] | None = None,
        excluded_titles: set[str] | None = None,
        inspector: Callable[[int, int], ElementSnapshot] = inspect_point,
        on_event: Callable[[RecordedEvent], None] | None = None,
    ) -> None:
        self.excluded_hwnds: set[int] = set(excluded_hwnds or set())
        self.excluded_titles: set[str] = {t.lower() for t in (excluded_titles or {"WinRobo"})}
        self._inspector = inspector
        self._on_event = on_event
        self._events: list[RecordedEvent] = []
        self._lock = threading.Lock()
        self._recording = False
        self._paused = False
        self._mouse_listener: Any = None
        self._key_listener: Any = None

    @property
    def is_recording(self) -> bool:
        return self._recording

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def events(self) -> list[RecordedEvent]:
        with self._lock:
            return list(self._events)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()

    def _is_excluded(self, hwnd: int, title: str) -> bool:
        if hwnd and hwnd in self.excluded_hwnds:
            return True
        tl = title.strip().lower()
        return any(ex and ex in tl for ex in self.excluded_titles)

    def record_mouse_click(self, x: int, y: int, button: str = "left") -> RecordedEvent | None:
        if not self._recording or self._paused:
            return None
        snap = self._inspector(int(x), int(y))
        if self._is_excluded(snap.hwnd, snap.window_title):
            return None
        kind: Literal["click", "right_click"] = "right_click" if button == "right" else "click"
        ev = RecordedEvent(
            kind=kind,
            timestamp=time.monotonic(),
            window_title=snap.window_title,
            hwnd=snap.hwnd,
            element_name=snap.element_name,
            control_type=snap.control_type,
            abs_x=snap.abs_x,
            abs_y=snap.abs_y,
            rel_x=snap.rel_x,
            rel_y=snap.rel_y,
        )
        with self._lock:
            self._events.append(ev)
        if self._on_event:
            self._on_event(ev)
        return ev

    def record_key_press(self, *, char: str | None = None, key_name: str | None = None) -> RecordedEvent | None:
        if not self._recording or self._paused:
            return None
        if char and char.isprintable():
            ev = RecordedEvent(kind="char", timestamp=time.monotonic(), key=char)
        elif key_name:
            ev = RecordedEvent(kind="key", timestamp=time.monotonic(), key=key_name.lower())
        else:
            return None
        with self._lock:
            self._events.append(ev)
        if self._on_event:
            self._on_event(ev)
        return ev

    def start(self, *, attach_hooks: bool = True) -> None:
        self.clear()
        self._recording = True
        self._paused = False
        if not attach_hooks:
            return

        from pynput import keyboard, mouse

        def _on_click(x: int, y: int, button: Any, pressed: bool) -> None:
            if not pressed:
                return
            btn = "right" if button == mouse.Button.right else "left"
            self.record_mouse_click(x, y, button=btn)

        def _on_press(key: Any) -> None:
            try:
                ch = key.char
                if ch:
                    self.record_key_press(char=ch)
                    return
            except AttributeError:
                pass
            name = getattr(key, "name", str(key)).replace("Key.", "")
            if name in ("shift", "shift_l", "shift_r", "ctrl_l", "ctrl_r", "alt_l", "alt_r"):
                return
            self.record_key_press(key_name=name)

        self._mouse_listener = mouse.Listener(on_click=_on_click)
        self._key_listener = keyboard.Listener(on_press=_on_press)
        self._mouse_listener.start()
        self._key_listener.start()

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    def stop(self) -> list[RecordedEvent]:
        self._recording = False
        self._paused = False
        for listener in (self._mouse_listener, self._key_listener):
            if listener is not None:
                try:
                    listener.stop()
                except Exception:
                    pass
        self._mouse_listener = None
        self._key_listener = None
        return self.events
