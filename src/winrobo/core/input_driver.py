"""Low-level Windows mouse and keyboard input driver using Win32 SendInput."""

from __future__ import annotations

import ctypes
import time
from dataclasses import dataclass, field

from winrobo.core.errors import ExecutionCancelledError
from winrobo.core.execution_guard import stop_requested

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", ctypes.c_ulong),
        ("wParamL", ctypes.c_ushort),
        ("wParamH", ctypes.c_ushort),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("_u",)
    _fields_ = [("type", ctypes.c_ulong), ("_u", _INPUT_UNION)]


VK_MAP: dict[str, int] = {
    "backspace": 0x08,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "shift": 0x10,
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "menu": 0x12,
    "esc": 0x1B,
    "escape": 0x1B,
    "space": 0x20,
    "pageup": 0x21,
    "pagedown": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "insert": 0x2D,
    "delete": 0x2E,
    "del": 0x2E,
    "win": 0x5B,
    "f1": 0x70,
    "f2": 0x71,
    "f3": 0x72,
    "f4": 0x73,
    "f5": 0x74,
    "f6": 0x75,
    "f7": 0x76,
    "f8": 0x77,
    "f9": 0x78,
    "f10": 0x79,
    "f11": 0x7A,
    "f12": 0x7B,
}


EXTENDED_VKS: frozenset[int] = frozenset(
    {
        0x21,  # pageup
        0x22,  # pagedown
        0x23,  # end
        0x24,  # home
        0x25,  # left
        0x26,  # up
        0x27,  # right
        0x28,  # down
        0x2D,  # insert
        0x2E,  # delete
        0x5B,  # win
    }
)


def resolve_vk(key: str) -> int:
    k = key.strip().lower()
    if k in VK_MAP:
        return VK_MAP[k]
    if len(k) == 1:
        ch = k.upper()
        if "A" <= ch <= "Z" or "0" <= ch <= "9":
            return ord(ch)
    raise ValueError(f"Unsupported key name: {key!r}")


def _send_inputs(inputs: list[INPUT]) -> None:
    if not inputs:
        return
    arr = (INPUT * len(inputs))(*inputs)
    ctypes.windll.user32.SendInput(len(inputs), ctypes.byref(arr), ctypes.sizeof(INPUT))  # type: ignore[attr-defined]


@dataclass
class InputDriver:
    """Sends physical mouse and keyboard events on Windows (or records them in dry_run mode)."""

    dry_run: bool = False
    recorded_actions: list[tuple[str, tuple]] = field(default_factory=list)

    def move(self, x: int, y: int) -> None:
        self.recorded_actions.append(("move", (x, y)))
        if self.dry_run:
            return
        ctypes.windll.user32.SetCursorPos(int(x), int(y))  # type: ignore[attr-defined]

    def click(self, x: int, y: int) -> None:
        self.recorded_actions.append(("click", (x, y)))
        if self.dry_run:
            return
        ctypes.windll.user32.SetCursorPos(int(x), int(y))  # type: ignore[attr-defined]
        time.sleep(0.02)
        _send_inputs(
            [
                INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dwFlags=MOUSEEVENTF_LEFTDOWN)),
                INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dwFlags=MOUSEEVENTF_LEFTUP)),
            ]
        )

    def double_click(self, x: int, y: int) -> None:
        self.recorded_actions.append(("double_click", (x, y)))
        if self.dry_run:
            return
        self.click(x, y)
        time.sleep(0.05)
        self.click(x, y)

    def right_click(self, x: int, y: int) -> None:
        self.recorded_actions.append(("right_click", (x, y)))
        if self.dry_run:
            return
        ctypes.windll.user32.SetCursorPos(int(x), int(y))  # type: ignore[attr-defined]
        time.sleep(0.02)
        _send_inputs(
            [
                INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dwFlags=MOUSEEVENTF_RIGHTDOWN)),
                INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dwFlags=MOUSEEVENTF_RIGHTUP)),
            ]
        )

    def type_text(self, text: str, interval: float = 0.005) -> None:
        self.recorded_actions.append(("type_text", (text,)))
        if self.dry_run:
            return
        for ch in text:
            if ch == "\n":
                self.press("enter")
                continue
            code = ord(ch)
            _send_inputs(
                [
                    INPUT(
                        type=INPUT_KEYBOARD,
                        ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE),
                    ),
                    INPUT(
                        type=INPUT_KEYBOARD,
                        ki=KEYBDINPUT(
                            wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
                        ),
                    ),
                ]
            )
            if interval > 0:
                time.sleep(interval)

    def press(self, key_combo: str) -> None:
        """Press a single key ('enter') or chord ('ctrl+s', 'alt+f4')."""
        parts = [p.strip() for p in key_combo.split("+") if p.strip()]
        vks = [resolve_vk(p) for p in parts]
        self.recorded_actions.append(("press", (key_combo,)))
        if self.dry_run:
            return
        downs = [
            INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(
                    wVk=vk,
                    dwFlags=KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0,
                ),
            )
            for vk in vks
        ]
        ups = [
            INPUT(
                type=INPUT_KEYBOARD,
                ki=KEYBDINPUT(
                    wVk=vk,
                    dwFlags=(KEYEVENTF_EXTENDEDKEY if vk in EXTENDED_VKS else 0) | KEYEVENTF_KEYUP,
                ),
            )
            for vk in reversed(vks)
        ]
        _send_inputs(downs + ups)

    def scroll(self, clicks: int, x: int | None = None, y: int | None = None) -> None:
        """Scroll mouse wheel vertically (positive=up, negative=down)."""
        self.recorded_actions.append(("scroll", (clicks, x, y)))
        if self.dry_run:
            return
        if x is not None and y is not None:
            ctypes.windll.user32.SetCursorPos(int(x), int(y))  # type: ignore[attr-defined]
            time.sleep(0.02)
        delta = int(clicks) * 120
        _send_inputs(
            [
                INPUT(
                    type=INPUT_MOUSE,
                    mi=MOUSEINPUT(
                        mouseData=ctypes.c_ulong(delta & 0xFFFFFFFF).value,
                        dwFlags=MOUSEEVENTF_WHEEL,
                    ),
                )
            ]
        )

    def hscroll(self, clicks: int, x: int | None = None, y: int | None = None) -> None:
        """Scroll mouse wheel horizontally (positive=right, negative=left)."""
        self.recorded_actions.append(("hscroll", (clicks, x, y)))
        if self.dry_run:
            return
        if x is not None and y is not None:
            ctypes.windll.user32.SetCursorPos(int(x), int(y))  # type: ignore[attr-defined]
            time.sleep(0.02)
        delta = int(clicks) * 120
        _send_inputs(
            [
                INPUT(
                    type=INPUT_MOUSE,
                    mi=MOUSEINPUT(
                        mouseData=ctypes.c_ulong(delta & 0xFFFFFFFF).value,
                        dwFlags=MOUSEEVENTF_HWHEEL,
                    ),
                )
            ]
        )

    def drag(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        *,
        duration: float = 0.25,
        steps: int = 12,
    ) -> None:
        """Smoothly drag with left mouse button from (x1, y1) to (x2, y2)."""
        self.recorded_actions.append(("drag", (x1, y1, x2, y2)))
        if self.dry_run:
            return
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        user32.SetCursorPos(int(x1), int(y1))
        time.sleep(0.03)
        _send_inputs([INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dwFlags=MOUSEEVENTF_LEFTDOWN))])
        try:
            n_steps = max(2, int(steps))
            step_sleep = max(0.005, duration / n_steps)
            for i in range(1, n_steps + 1):
                if stop_requested():
                    raise ExecutionCancelledError("Drag cancelled")
                t = i / n_steps
                nx = int(round(x1 + (x2 - x1) * t))
                ny = int(round(y1 + (y2 - y1) * t))
                user32.SetCursorPos(nx, ny)
                time.sleep(step_sleep)
        finally:
            _send_inputs([INPUT(type=INPUT_MOUSE, mi=MOUSEINPUT(dwFlags=MOUSEEVENTF_LEFTUP))])

    def clipboard_set(self, text: str) -> None:
        """Set Unicode text into the Windows clipboard."""
        self.recorded_actions.append(("clipboard_set", (text,)))
        if self.dry_run:
            return
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p

        data = (text + "\0").encode("utf-16-le")
        for _ in range(5):
            if user32.OpenClipboard(0):
                break
            time.sleep(0.02)
        else:
            raise OSError("Failed to open Windows clipboard")
        try:
            user32.EmptyClipboard()
            h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
            if not h_mem:
                raise MemoryError("GlobalAlloc failed")
            ptr = kernel32.GlobalLock(h_mem)
            ctypes.memmove(ptr, data, len(data))
            kernel32.GlobalUnlock(h_mem)
            user32.SetClipboardData(CF_UNICODETEXT, h_mem)
        finally:
            user32.CloseClipboard()

    def clipboard_get(self) -> str:
        """Read Unicode text from the Windows clipboard."""
        self.recorded_actions.append(("clipboard_get", ()))
        if self.dry_run:
            return ""
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        user32.GetClipboardData.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]

        for _ in range(5):
            if user32.OpenClipboard(0):
                break
            time.sleep(0.02)
        else:
            return ""
        try:
            handle = user32.GetClipboardData(CF_UNICODETEXT)
            if not handle:
                return ""
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                return ""
            try:
                return ctypes.wstring_at(ptr)
            finally:
                kernel32.GlobalUnlock(handle)
        finally:
            user32.CloseClipboard()
