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
    automation_id: str = ""
    enabled: bool = True

    @property
    def center(self) -> tuple[int, int]:
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "control_type": self.control_type,
            "automation_id": self.automation_id,
            "bbox": list(self.bbox),
            "center": list(self.center),
            "enabled": self.enabled,
            "source": "uia",
        }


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

    def maximize(self, window: NativeWindowRef) -> None:
        try:
            window.wrapper.maximize()
            return
        except Exception:
            pass
        if window.hwnd:
            try:
                # SW_MAXIMIZE = 3
                ctypes.windll.user32.ShowWindow(int(window.hwnd), 3)  # type: ignore[attr-defined]
            except Exception:
                pass

    def minimize(self, window: NativeWindowRef) -> None:
        try:
            window.wrapper.minimize()
            return
        except Exception:
            pass
        if window.hwnd:
            try:
                # SW_MINIMIZE = 6
                ctypes.windll.user32.ShowWindow(int(window.hwnd), 6)  # type: ignore[attr-defined]
            except Exception:
                pass

    def restore(self, window: NativeWindowRef) -> None:
        try:
            window.wrapper.restore()
            return
        except Exception:
            pass
        if window.hwnd:
            try:
                # SW_RESTORE = 9
                ctypes.windll.user32.ShowWindow(int(window.hwnd), 9)  # type: ignore[attr-defined]
            except Exception:
                pass

    def move_resize(self, window: NativeWindowRef, x: int, y: int, width: int, height: int) -> None:
        try:
            move_fn = getattr(window.wrapper, "move_window", None)
            if callable(move_fn):
                move_fn(x=int(x), y=int(y), width=int(width), height=int(height), repaint=True)
                return
        except Exception:
            pass
        if window.hwnd:
            try:
                ctypes.windll.user32.MoveWindow(  # type: ignore[attr-defined]
                    int(window.hwnd), int(x), int(y), int(width), int(height), True
                )
            except Exception:
                pass

    def set_range_value(self, match: NativeElementMatch, value: float) -> bool:
        """Set numeric value on a Slider / Spinner via UIA RangeValuePattern."""
        wrapper = match.wrapper
        if wrapper is None:
            return False
        try:
            iface = getattr(wrapper, "iface_range_value", None)
            if iface is not None:
                iface.SetValue(float(value))
                return True
        except Exception:
            pass
        set_fn = getattr(wrapper, "set_value", None)
        if callable(set_fn):
            try:
                set_fn(float(value))
                return True
            except Exception:
                pass
        return False

    def get_range_value(self, match: NativeElementMatch) -> float | None:
        """Read numeric value from a Slider / Spinner via UIA RangeValuePattern."""
        wrapper = match.wrapper
        if wrapper is None:
            return None
        try:
            iface = getattr(wrapper, "iface_range_value", None)
            if iface is not None:
                return float(iface.CurrentValue)
        except Exception:
            pass
        val_fn = getattr(wrapper, "value", None)
        if callable(val_fn):
            try:
                return float(val_fn())
            except Exception:
                pass
        return None

    def get_table_cell(
        self,
        window: NativeWindowRef | None,
        row: int,
        col: int,
        *,
        table_target: str | None = None,
    ) -> NativeElementMatch | None:
        """Locate a cell (0-indexed row, col) inside a UIA Table / DataGrid control."""
        if window is None or window.wrapper is None:
            return None
        table_match: NativeElementMatch | None = None
        if table_target:
            table_match = (
                self.find_element(window, table_target, control_type="Table")
                or self.find_element(window, table_target, control_type="DataGrid")
                or self.find_element(window, table_target)
            )
        else:
            tables = self.list_elements(window, control_type="Table", include_unnamed=True)
            if not tables:
                tables = self.list_elements(window, control_type="DataGrid", include_unnamed=True)
            table_match = tables[0] if tables else None

        if table_match is None or table_match.wrapper is None:
            return None

        wrapper = table_match.wrapper
        # 1. Try UIA GridPattern GetItem(row, col)
        try:
            grid = getattr(wrapper, "iface_grid", None)
            if grid is not None:
                cell_elem = grid.GetItem(int(row), int(col))
                if cell_elem is not None:
                    name = (
                        getattr(cell_elem, "CurrentName", None)
                        or (cell_elem.window_text() if hasattr(cell_elem, "window_text") else "")
                        or ""
                    )
                    rect = (
                        cell_elem.rectangle()
                        if hasattr(cell_elem, "rectangle")
                        else getattr(cell_elem, "CurrentBoundingRectangle", None)
                    )
                    if rect is not None:
                        bbox = (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))
                    else:
                        bbox = table_match.bbox
                    return NativeElementMatch(
                        label=str(name),
                        control_type="DataItem",
                        bbox=bbox,
                        wrapper=cell_elem,
                    )
        except Exception:
            pass

        # 2. Fallback: traverse DataItem/Row children
        try:
            rows_fn = getattr(wrapper, "children", None)
            if callable(rows_fn):
                rows = [
                    c
                    for c in rows_fn()
                    if str(getattr(getattr(c, "element_info", None), "control_type", "")).lower()
                    in ("dataitem", "listitem", "row")
                ]
                if 0 <= row < len(rows):
                    cells = list(rows[row].children()) if hasattr(rows[row], "children") else []
                    if 0 <= col < len(cells):
                        cell = cells[col]
                        name = (
                            cell.window_text()
                            if hasattr(cell, "window_text")
                            else getattr(getattr(cell, "element_info", None), "name", "")
                        ) or ""
                        rect = cell.rectangle()
                        bbox = (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))
                        return NativeElementMatch(
                            label=str(name),
                            control_type=str(getattr(getattr(cell, "element_info", None), "control_type", "DataItem")),
                            bbox=bbox,
                            wrapper=cell,
                        )
        except Exception:
            pass
        return None

    def select_option(self, match: NativeElementMatch, option: str | int) -> bool:
        """Attempt direct UIA selection on a ComboBox / ListBox wrapper."""
        wrapper = match.wrapper
        if wrapper is None:
            return False
        select_fn = getattr(wrapper, "select", None)
        if callable(select_fn):
            try:
                select_fn(option)
                return True
            except Exception:
                pass
        return False

    def expand_element(self, match: NativeElementMatch) -> bool:
        """Attempt to expand a UIA ComboBox / ExpandCollapse control."""
        wrapper = match.wrapper
        if wrapper is None:
            return False
        expand_fn = getattr(wrapper, "expand", None)
        if callable(expand_fn):
            try:
                expand_fn()
                return True
            except Exception:
                pass
        return False

    def get_toggle_state(self, match: NativeElementMatch) -> bool | None:
        """Return True (checked), False (unchecked), or None (unknown/indeterminate)."""
        wrapper = match.wrapper
        if wrapper is None:
            return None
        get_state = getattr(wrapper, "get_toggle_state", None)
        if callable(get_state):
            try:
                state = get_state()
                if state in (0, False):
                    return False
                if state in (1, True):
                    return True
                return None
            except Exception:
                pass
        try:
            iface = getattr(wrapper, "iface_toggle", None)
            if iface is not None:
                state = int(iface.CurrentToggleState)
                if state == 0:
                    return False
                if state == 1:
                    return True
        except Exception:
            pass
        # SelectionItemPattern fallback (RadioButton / some WPF & WinUI toggle buttons)
        is_sel = getattr(wrapper, "is_selected", None)
        if callable(is_sel):
            try:
                return bool(is_sel())
            except Exception:
                pass
        try:
            sel_iface = getattr(wrapper, "iface_selection_item", None)
            if sel_iface is not None:
                return bool(sel_iface.CurrentIsSelected)
        except Exception:
            pass
        return None

    def get_element_value(self, match: NativeElementMatch) -> str:
        """Extract the current text/value of a UIA Edit, ComboBox, or Text control."""
        wrapper = match.wrapper
        if wrapper is None:
            return match.label
        for attr in ("selected_text", "get_value"):
            fn = getattr(wrapper, attr, None)
            if callable(fn):
                try:
                    val = fn()
                    if val is not None:
                        return str(val)
                except Exception:
                    pass
        try:
            iface = getattr(wrapper, "iface_value", None)
            if iface is not None and iface.CurrentValue is not None:
                return str(iface.CurrentValue)
        except Exception:
            pass
        try:
            txt = wrapper.window_text()
            if txt is not None:
                return str(txt)
        except Exception:
            pass
        return match.label

    def _iter_descendants(
        self,
        window: NativeWindowRef,
        *,
        control_type: str | None = None,
    ) -> list[Any]:
        if control_type:
            try:
                return list(window.wrapper.descendants(control_type=control_type))
            except TypeError:
                pass
            except Exception:
                return []
        try:
            return list(window.wrapper.descendants())
        except Exception:
            return []

    def list_elements(
        self,
        window: NativeWindowRef | None,
        *,
        control_type: str | None = None,
        include_unnamed: bool = False,
        max_elements: int = 500,
    ) -> list[NativeElementMatch]:
        """Enumerate visible UIA elements (UIMap) inside a window, optionally filtered by control_type."""
        if window is None or window.wrapper is None:
            return []

        descendants = self._iter_descendants(window, control_type=control_type)
        results: list[NativeElementMatch] = []
        for elem in descendants:
            if len(results) >= max_elements:
                break
            try:
                ctype = str(elem.element_info.control_type or "")
                if control_type and ctype.lower() != control_type.lower():
                    continue
                name = (elem.window_text() or elem.element_info.name or "").strip()
                auto_id = (getattr(elem.element_info, "automation_id", "") or "").strip()
                if not include_unnamed and not name and not auto_id:
                    continue

                rect = elem.rectangle()
                bbox = (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))
                if bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
                    continue

                enabled = True
                try:
                    if hasattr(elem, "is_enabled"):
                        enabled = bool(elem.is_enabled())
                except Exception:
                    enabled = True

                results.append(
                    NativeElementMatch(
                        label=name or auto_id,
                        control_type=ctype,
                        bbox=bbox,
                        wrapper=elem,
                        automation_id=auto_id,
                        enabled=enabled,
                    )
                )
            except Exception:
                continue
        return results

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

        descendants = self._iter_descendants(window, control_type=control_type)
        if not descendants:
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

                enabled = True
                try:
                    if hasattr(elem, "is_enabled"):
                        enabled = bool(elem.is_enabled())
                except Exception:
                    enabled = True

                match = NativeElementMatch(
                    label=name or auto_id,
                    control_type=str(elem.element_info.control_type or ""),
                    bbox=bbox,
                    wrapper=elem,
                    automation_id=auto_id,
                    enabled=enabled,
                )
                if is_exact:
                    return match
                if best_partial is None:
                    best_partial = match
            except Exception:
                continue

        return best_partial
