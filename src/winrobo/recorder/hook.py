"""Global mouse/keyboard action recorder with self-window exclusion."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from winrobo.recorder.inspector import ElementSnapshot, can_record_focused_input, inspect_point


@dataclass(frozen=True)
class RecordedEvent:
    kind: Literal["click", "right_click", "char", "key", "scroll", "drag"]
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
    vision_label: str = ""
    end_x: int = 0
    end_y: int = 0
    scroll_clicks: int = 0


_MODIFIER_ALIASES: dict[str, str] = {
    "ctrl": "ctrl",
    "ctrl_l": "ctrl",
    "ctrl_r": "ctrl",
    "control": "ctrl",
    "alt": "alt",
    "alt_l": "alt",
    "alt_r": "alt",
    "alt_gr": "alt",
    "shift": "shift",
    "shift_l": "shift",
    "shift_r": "shift",
    "cmd": "win",
    "cmd_l": "win",
    "cmd_r": "win",
    "win": "win",
}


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
        self._active_modifiers: set[str] = set()
        self._hook_listener: Any = None
        self.suppressed_keys = 0
        self._last_left_down: tuple[int, int, float] | None = None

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
            vision_label=snap.vision_label,
        )
        with self._lock:
            self._events.append(ev)
        if self._on_event:
            self._on_event(ev)
        return ev

    def record_mouse_scroll(self, x: int, y: int, clicks: int) -> RecordedEvent | None:
        if not self._recording or self._paused or clicks == 0:
            return None
        snap = self._inspector(int(x), int(y))
        if self._is_excluded(snap.hwnd, snap.window_title):
            return None
        ev = RecordedEvent(
            kind="scroll",
            timestamp=time.monotonic(),
            window_title=snap.window_title,
            hwnd=snap.hwnd,
            abs_x=snap.abs_x,
            abs_y=snap.abs_y,
            scroll_clicks=int(clicks),
        )
        with self._lock:
            self._events.append(ev)
        if self._on_event:
            self._on_event(ev)
        return ev

    def record_mouse_drag(
        self, x1: int, y1: int, x2: int, y2: int
    ) -> RecordedEvent | None:
        if not self._recording or self._paused:
            return None
        snap = self._inspector(int(x1), int(y1))
        if self._is_excluded(snap.hwnd, snap.window_title):
            return None
        ev = RecordedEvent(
            kind="drag",
            timestamp=time.monotonic(),
            window_title=snap.window_title,
            hwnd=snap.hwnd,
            element_name=snap.element_name,
            control_type=snap.control_type,
            abs_x=int(x1),
            abs_y=int(y1),
            end_x=int(x2),
            end_y=int(y2),
            vision_label=snap.vision_label,
        )
        with self._lock:
            # Replace the preceding left-click at (x1, y1) with this drag event if present
            if (
                self._events
                and self._events[-1].kind == "click"
                and self._events[-1].abs_x == int(x1)
                and self._events[-1].abs_y == int(y1)
            ):
                self._events[-1] = ev
            else:
                self._events.append(ev)
        if self._on_event:
            self._on_event(ev)
        return ev

    def record_key_press(
        self,
        *,
        char: str | None = None,
        key_name: str | None = None,
        modifiers: set[str] | None = None,
    ) -> RecordedEvent | None:
        if not self._recording or self._paused:
            return None
        if self._hook_listener is not None and not can_record_focused_input():
            self.suppressed_keys += 1
            return None
        mods = set(modifiers) if modifiers is not None else set(self._active_modifiers)

        # Decode Win32 Ctrl+A..Z control characters (0x01..0x1A) back to 'a'..'z'
        if char and len(char) == 1 and 1 <= ord(char) <= 26 and "ctrl" in mods:
            key_name = chr(ord("a") + ord(char) - 1)
            char = None

        non_shift_mods = [m for m in ("ctrl", "alt", "win") if m in mods]
        if non_shift_mods:
            base = (key_name or (char.lower() if char else "")).strip().lower()
            if not base or base in _MODIFIER_ALIASES:
                return None
            ordered = non_shift_mods + (["shift"] if "shift" in mods else []) + [base]
            ev = RecordedEvent(kind="key", timestamp=time.monotonic(), key="+".join(ordered))
        elif char and char.isprintable():
            ev = RecordedEvent(kind="char", timestamp=time.monotonic(), key=char)
        elif key_name:
            k = key_name.lower()
            if k in _MODIFIER_ALIASES:
                return None
            ev = RecordedEvent(kind="key", timestamp=time.monotonic(), key=k)
        else:
            return None

        with self._lock:
            self._events.append(ev)
        if self._on_event:
            self._on_event(ev)
        return ev

    def start(self, *, attach_hooks: bool = True) -> None:
        self.clear()
        self.suppressed_keys = 0
        self._recording = True
        self._paused = False
        if not attach_hooks:
            return

        from winrobo.core.win32_hooks import Win32InputHookListener

        def _on_click(x: int, y: int, btn: str) -> None:
            if btn == "left":
                self._last_left_down = (x, y, time.monotonic())
            self.record_mouse_click(x, y, button=btn)

        def _on_mouse_up(x: int, y: int, btn: str) -> None:
            if btn == "left" and self._last_left_down is not None:
                x1, y1, _t1 = self._last_left_down
                self._last_left_down = None
                if abs(x - x1) >= 12 or abs(y - y1) >= 12:
                    self.record_mouse_drag(x1, y1, x, y)

        def _on_wheel(x: int, y: int, clicks: int) -> None:
            self.record_mouse_scroll(x, y, clicks)

        def _on_key_down(ch: str | None, name: str | None) -> None:
            if name:
                mod = _MODIFIER_ALIASES.get(name.lower())
                if mod:
                    self._active_modifiers.add(mod)
                    return
            self.record_key_press(char=ch, key_name=name)

        def _on_key_up(name: str) -> None:
            mod = _MODIFIER_ALIASES.get(name.lower())
            if mod:
                self._active_modifiers.discard(mod)

        self._active_modifiers.clear()
        self._last_left_down = None
        self._hook_listener = Win32InputHookListener(
            on_click=_on_click,
            on_mouse_up=_on_mouse_up,
            on_wheel=_on_wheel,
            on_key_down=_on_key_down,
            on_key_up=_on_key_up,
        )
        self._hook_listener.start()

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    def stop(self) -> list[RecordedEvent]:
        self._recording = False
        self._paused = False
        if self._hook_listener is not None:
            try:
                self._hook_listener.stop()
            except Exception:
                pass
            self._hook_listener = None
        return self.events
