"""Screen and window capture utilities using mss."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass

import mss
from PIL import Image


@dataclass(frozen=True)
class CapturedScreen:
    image: Image.Image
    left: int
    top: int
    width: int
    height: int

    @property
    def offset(self) -> tuple[int, int]:
        return (self.left, self.top)


def enable_dpi_awareness() -> None:
    """Declare Per-Monitor V2 DPI awareness on Windows so pixel coordinates stay consistent."""
    try:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # type: ignore[attr-defined]
        except Exception:
            pass


def get_window_rect(hwnd: int) -> tuple[int, int, int, int]:
    """Return (left, top, right, bottom) in physical screen pixels for a Win32 HWND."""
    class RECT(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    rect = RECT()
    ok = ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))  # type: ignore[attr-defined]
    if not ok:
        raise OSError(f"GetWindowRect failed for hwnd={hwnd}")
    return (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))


def capture_screen(region: tuple[int, int, int, int] | None = None) -> CapturedScreen:
    """Capture the primary screen or a (left, top, width, height) region."""
    with mss.mss() as sct:
        if region is None:
            mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            grab_area = {
                "left": int(mon["left"]),
                "top": int(mon["top"]),
                "width": int(mon["width"]),
                "height": int(mon["height"]),
            }
        else:
            left, top, width, height = region
            grab_area = {
                "left": int(left),
                "top": int(top),
                "width": max(1, int(width)),
                "height": max(1, int(height)),
            }
        shot = sct.grab(grab_area)
        img = Image.frombytes("RGB", shot.size, shot.rgb)
        return CapturedScreen(
            image=img,
            left=grab_area["left"],
            top=grab_area["top"],
            width=img.width,
            height=img.height,
        )


def capture_window(hwnd: int) -> CapturedScreen:
    """Capture the bounding rectangle of a Win32 window handle."""
    left, top, right, bottom = get_window_rect(hwnd)
    width = max(1, right - left)
    height = max(1, bottom - top)
    return capture_screen((left, top, width, height))
