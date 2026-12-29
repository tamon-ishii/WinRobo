"""Native Windows UI Automation backend wrapping pywinauto."""

from __future__ import annotations

import ctypes
import re
import subprocess
import time
from dataclasses import dataclass
from typing import Any

from winrobo.core.errors import WindowNotFoundError


@dataclass
class NativeWindowRef:
    hwnd: int
    title: str
    wrapper: Any


@dataclass
class NativeElementMatch:
    label: str
    control_type: str
    bbox: tuple[int, int, int, int]
    wrapper: Any

    @property
    def center(self) -> tuple[int, int]:
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)


class PywinautoBackend:
    """Thin wrapper over pywinauto UIA backend for fast native element resolution."""

    def __init__(self, backend: str = "uia") -> None:
        self.backend = backend

    def _desktop(self) -> Any:
        from pywinauto import Desktop

        return Desktop(backend=self.backend)

    def list_windows(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        try:
            for win in self._desktop().windows():
                try:
                    title = win.window_text()
                    if title and win.is_visible():
                        result.append({"hwnd": int(win.handle), "title": title})
                except Exception:
                    continue
        except Exception:
            pass
        return result

    def find_window(
        self,
        title: str,
        *,
        timeout: float = 5.0,
        regex: bool = False,
        parent: NativeWindowRef | None = None,
    ) -> NativeWindowRef:
        deadline = time.monotonic() + max(0.0, timeout)
        pattern = re.compile(title, re.IGNORECASE) if regex else None
        needle = title.lower()

        def _matches(wtext: str) -> bool:
            if not wtext:
                return False
            return bool(pattern.search(wtext)) if pattern else (needle in wtext.lower())

        while True:
            # 1. Check modal child dialog windows under `parent` first (e.g., Save As dialogs)
            if parent is not None and parent.wrapper is not None:
                try:
                    for child in parent.wrapper.children(control_type="Window"):
                        try:
                            wtext = child.window_text() or ""
                            if child.is_visible() and _matches(wtext):
                                return NativeWindowRef(
                                    hwnd=int(child.handle), title=wtext, wrapper=child
                                )
                        except Exception:
                            continue
                except Exception:
                    pass

            # 2. Check top-level desktop windows (and their direct modal dialog children)
            try:
                for win in self._desktop().windows():
                    try:
                        wtext = win.window_text() or ""
                        if not win.is_visible():
                            continue
                        if _matches(wtext):
                            return NativeWindowRef(
                                hwnd=int(win.handle), title=wtext, wrapper=win
                            )
                        for child in win.children(control_type="Window"):
                            try:
                                ctext = child.window_text() or ""
                                if child.is_visible() and _matches(ctext):
                                    return NativeWindowRef(
                                        hwnd=int(child.handle), title=ctext, wrapper=child
                                    )
                            except Exception:
                                continue
                    except Exception:
                        continue
            except Exception:
                pass
            if time.monotonic() >= deadline:
                raise WindowNotFoundError(f"Window matching {title!r} not found within {timeout}s")
            time.sleep(0.15)

    def launch(
        self,
        command: str | list[str],
        *,
        title: str | None = None,
        timeout: float = 10.0,
    ) -> NativeWindowRef | None:
        if isinstance(command, str):
            subprocess.Popen(command, shell=True)
        else:
            subprocess.Popen(command)
        if title:
            return self.find_window(title, timeout=timeout)
        return None

    def focus(self, window: NativeWindowRef) -> None:
        try:
            window.wrapper.set_focus()
            return
        except Exception:
            pass
        # Stronger Win32 foreground fallback (handles Windows focus lock / minimized windows)
        try:
            user32 = ctypes.windll.user32  # type: ignore[attr-defined]
            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            hwnd = int(window.hwnd)
            if hwnd:
                # SW_RESTORE = 9
                if user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)
                fg = user32.GetForegroundWindow()
                cur_tid = kernel32.GetCurrentThreadId()
                fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
                attached = False
                if fg_tid and fg_tid != cur_tid:
                    attached = bool(user32.AttachThreadInput(fg_tid, cur_tid, True))
                try:
                    user32.BringWindowToTop(hwnd)
                    user32.SetForegroundWindow(hwnd)
                finally:
                    if attached:
                        user32.AttachThreadInput(fg_tid, cur_tid, False)
        except Exception:
            try:
                window.wrapper.restore()
                window.wrapper.set_focus()
            except Exception:
                pass

    def close(self, window: NativeWindowRef) -> None:
        try:
            window.wrapper.close()
        except Exception:
            pass

    def find_element(
        self,
        window: NativeWindowRef | None,
        label: str,
        *,
        control_type: str | None = None,
    ) -> NativeElementMatch | None:
        if window is None or window.wrapper is None:
            return None
        needle = label.strip().lower()
        if not needle:
            return None

        try:
            descendants = window.wrapper.descendants()
        except Exception:
            return None

        best_partial: NativeElementMatch | None = None
        for elem in descendants:
            try:
                if control_type:
                    ctype = str(elem.element_info.control_type or "")
                    if ctype.lower() != control_type.lower():
                        continue
                name = (elem.window_text() or elem.element_info.name or "").strip()
                auto_id = (getattr(elem.element_info, "automation_id", "") or "").strip()
                if not name and not auto_id:
                    continue

                name_l = name.lower()
                auto_l = auto_id.lower()
                is_exact = name_l == needle or auto_l == needle
                is_partial = needle in name_l or (auto_l and needle == auto_l)
                if not is_exact and not is_partial:
                    continue

                rect = elem.rectangle()
                bbox = (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))
                if bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
                    continue

                match = NativeElementMatch(
                    label=name or auto_id,
                    control_type=str(elem.element_info.control_type or ""),
                    bbox=bbox,
                    wrapper=elem,
                )
                if is_exact:
                    return match
                if best_partial is None:
                    best_partial = match
            except Exception:
                continue

        return best_partial
