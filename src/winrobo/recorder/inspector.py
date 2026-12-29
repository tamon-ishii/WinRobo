"""Inspects Windows UI element metadata at a screen coordinate during recording."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass

from winrobo.vision.screen_capture import get_window_rect


@dataclass(frozen=True)
class ElementSnapshot:
    window_title: str
    hwnd: int
    element_name: str
    control_type: str
    abs_x: int
    abs_y: int
    rel_x: int
    rel_y: int


def _get_root_window_at(x: int, y: int) -> tuple[int, str]:
    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    hwnd = user32.WindowFromPoint(POINT(int(x), int(y)))
    if not hwnd:
        return (0, "")
    # GA_ROOT = 2
    root = user32.GetAncestor(hwnd, 2) or hwnd
    length = user32.GetWindowTextLengthW(root)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(root, buf, length + 1)
    return (int(root), buf.value)


def inspect_point(x: int, y: int) -> ElementSnapshot:
    """Inspect the top-level window and UIA element under physical coordinates (x, y)."""
    hwnd, title = _get_root_window_at(x, y)
    rel_x, rel_y = int(x), int(y)
    if hwnd:
        try:
            left, top, _, _ = get_window_rect(hwnd)
            rel_x = int(x) - left
            rel_y = int(y) - top
        except OSError:
            pass

    elem_name = ""
    control_type = ""
    try:
        from pywinauto.uia_element_info import UIAElementInfo

        info = UIAElementInfo.from_point(int(x), int(y))
        if info is not None:
            elem_name = (info.name or "").strip()
            control_type = str(info.control_type or "")
    except Exception:
        pass

    return ElementSnapshot(
        window_title=title,
        hwnd=hwnd,
        element_name=elem_name,
        control_type=control_type,
        abs_x=int(x),
        abs_y=int(y),
        rel_x=rel_x,
        rel_y=rel_y,
    )
