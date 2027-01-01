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
    vision_label: str = ""


def can_record_focused_input() -> bool:
    """Unknown focus is sensitive. Never query the focused control's value."""
    try:
        import pythoncom
        from pywinauto.uia_defines import IUIA

        pythoncom.CoInitialize()
        try:
            focused = IUIA().get_focused_element()
            return bool(focused and focused.CurrentHasKeyboardFocus and not focused.CurrentIsPassword)
        finally:
            pythoncom.CoUninitialize()
    except Exception:
        return False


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


def _ocr_label_around(x: int, y: int, half_w: int = 110, half_h: int = 36) -> str:
    """Extract a local OCR label around (x, y) for non-UIA / Canvas clicks."""
    try:
        from winrobo.vision.ocr_engine import RapidOcrEngine
        from winrobo.vision.screen_capture import capture_screen

        left = max(0, int(x) - half_w)
        top = max(0, int(y) - half_h)
        shot = capture_screen((left, top, half_w * 2, half_h * 2))
        boxes = RapidOcrEngine().recognize(shot.image)
        if not boxes:
            return ""
        # Pick box closest to click center inside the crop
        cx, cy = int(x) - left, int(y) - top
        best = min(
            boxes,
            key=lambda b: (b.center[0] - cx) ** 2 + (b.center[1] - cy) ** 2,
        )
        return best.text.strip()
    except Exception:
        return ""


def inspect_point(x: int, y: int, *, ocr_fallback: bool = True) -> ElementSnapshot:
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
    allow_ocr = False
    try:
        from pywinauto.uia_element_info import UIAElementInfo

        info = UIAElementInfo.from_point(int(x), int(y))
        if info is not None:
            control_type = str(info.control_type or "")
            if not info.element.CurrentIsPassword:
                elem_name = (info.name or "").strip()
                allow_ocr = True
    except Exception:
        pass

    vision_label = ""
    if allow_ocr and not elem_name and ocr_fallback:
        vision_label = _ocr_label_around(int(x), int(y))

    return ElementSnapshot(
        window_title=title,
        hwnd=hwnd,
        element_name=elem_name,
        control_type=control_type,
        abs_x=int(x),
        abs_y=int(y),
        rel_x=rel_x,
        rel_y=rel_y,
        vision_label=vision_label,
    )
