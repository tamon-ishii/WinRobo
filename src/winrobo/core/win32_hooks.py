"""Pure Win32 ctypes global hotkeys and low-level mouse/keyboard hooks (replaces pynput)."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import threading
from typing import Any, Callable

from winrobo.core.input_driver import resolve_vk

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14

WM_QUIT = 0x0012
WM_HOTKEY = 0x0312
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONDOWN = 0x0204
WM_MOUSEWHEEL = 0x020A

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", wintypes.POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


_VK_TO_NAME: dict[int, str] = {
    0x08: "backspace",
    0x09: "tab",
    0x0D: "enter",
    0x10: "shift",
    0xA0: "shift_l",
    0xA1: "shift_r",
    0x11: "ctrl",
    0xA2: "ctrl_l",
    0xA3: "ctrl_r",
    0x12: "alt",
    0xA4: "alt_l",
    0xA5: "alt_r",
    0x1B: "esc",
    0x20: "space",
    0x21: "pageup",
    0x22: "pagedown",
    0x23: "end",
    0x24: "home",
    0x25: "left",
    0x26: "up",
    0x27: "right",
    0x28: "down",
    0x2D: "insert",
    0x2E: "delete",
    0x5B: "win",
    0x5C: "win",
    **{0x70 + i: f"f{i + 1}" for i in range(12)},
}


def parse_hotkey_spec(spec: str) -> tuple[int, int]:
    """Parse a hotkey string like '<ctrl>+<alt>+<esc>' or 'ctrl+shift+1' into (win32_mods, vk)."""
    parts = [p.strip().strip("<>").lower() for p in spec.split("+") if p.strip()]
    mods = MOD_NOREPEAT
    vk: int | None = None
    for part in parts:
        if part in ("ctrl", "control"):
            mods |= MOD_CONTROL
        elif part in ("alt", "menu"):
            mods |= MOD_ALT
        elif part == "shift":
            mods |= MOD_SHIFT
        elif part in ("win", "cmd", "super"):
            mods |= MOD_WIN
        else:
            vk = resolve_vk(part)
    if vk is None:
        raise ValueError(f"Hotkey spec missing main key: {spec!r}")
    return (mods, vk)


class Win32GlobalHotkeyListener:
    """Listens for a Windows global hotkey using RegisterHotKey (zero external dependencies)."""

    _next_id = 100
    _id_lock = threading.Lock()

    def __init__(self, hotkey: str, callback: Callable[[], None]) -> None:
        self.hotkey = hotkey
        self._callback = callback
        self._mods, self._vk = parse_hotkey_spec(hotkey)
        with self._id_lock:
            self._hotkey_id = Win32GlobalHotkeyListener._next_id
            Win32GlobalHotkeyListener._next_id += 1
        self._thread: threading.Thread | None = None
        self._thread_id: int = 0
        self._ready = threading.Event()
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        if self._running:
            return
        self._ready.clear()
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=1.5)

    def _run_loop(self) -> None:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        self._thread_id = int(kernel32.GetCurrentThreadId())

        # Ensure message queue exists before signalling ready
        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        registered = bool(user32.RegisterHotKey(None, self._hotkey_id, self._mods, self._vk))
        self._ready.set()
        if not registered:
            self._running = False
            return

        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == self._hotkey_id:
                    try:
                        self._callback()
                    except Exception:
                        pass
        finally:
            user32.UnregisterHotKey(None, self._hotkey_id)
            self._running = False

    def stop(self) -> None:
        tid = self._thread_id
        if tid:
            try:
                ctypes.windll.user32.PostThreadMessageW(tid, WM_QUIT, 0, 0)  # type: ignore[attr-defined]
            except Exception:
                pass
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        self._thread_id = 0
        self._running = False


class Win32InputHookListener:
    """Low-level Windows mouse & keyboard hook listener using SetWindowsHookExW."""

    def __init__(
        self,
        *,
        on_click: Callable[[int, int, str], None] | None = None,
        on_mouse_up: Callable[[int, int, str], None] | None = None,
        on_wheel: Callable[[int, int, int], None] | None = None,
        on_key_down: Callable[[str | None, str | None], None] | None = None,
        on_key_up: Callable[[str], None] | None = None,
    ) -> None:
        self._on_click = on_click
        self._on_mouse_up = on_mouse_up
        self._on_wheel = on_wheel
        self._on_key_down = on_key_down
        self._on_key_up = on_key_up
        self._thread: threading.Thread | None = None
        self._thread_id: int = 0
        self._ready = threading.Event()
        self._running = False
        # Keep strong references to ctypes callbacks for the lifetime of the hooks
        self._mouse_proc: Any = None
        self._kb_proc: Any = None

    def start(self) -> None:
        if self._running:
            return
        self._ready.clear()
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=1.5)

    @staticmethod
    def _vk_to_char(vk: int, scan: int) -> str | None:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        key_state = (ctypes.c_ubyte * 256)()
        user32.GetKeyboardState(key_state)
        buf = ctypes.create_unicode_buffer(8)
        rc = user32.ToUnicode(vk, scan, key_state, buf, len(buf), 0)
        if rc == 1:
            return buf.value[0]
        return None

    def _run_loop(self) -> None:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        user32.SetWindowsHookExW.restype = ctypes.c_void_p
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, wintypes.DWORD]
        user32.CallNextHookEx.restype = LRESULT
        user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]

        self._thread_id = int(kernel32.GetCurrentThreadId())

        def _mouse_cb(n_code: int, w_param: int, l_param: int) -> int:
            if n_code >= 0:
                if w_param in (WM_LBUTTONDOWN, WM_RBUTTONDOWN) and self._on_click is not None:
                    info = ctypes.cast(l_param, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                    btn = "right" if w_param == WM_RBUTTONDOWN else "left"
                    try:
                        self._on_click(int(info.pt.x), int(info.pt.y), btn)
                    except Exception:
                        pass
                elif w_param == WM_LBUTTONUP and self._on_mouse_up is not None:
                    info = ctypes.cast(l_param, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                    try:
                        self._on_mouse_up(int(info.pt.x), int(info.pt.y), "left")
                    except Exception:
                        pass
                elif w_param == WM_MOUSEWHEEL and self._on_wheel is not None:
                    info = ctypes.cast(l_param, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                    raw_delta = ctypes.c_short((int(info.mouseData) >> 16) & 0xFFFF).value
                    clicks = int(round(raw_delta / 120.0))
                    if clicks != 0:
                        try:
                            self._on_wheel(int(info.pt.x), int(info.pt.y), clicks)
                        except Exception:
                            pass
            return int(user32.CallNextHookEx(None, n_code, w_param, l_param))

        def _kb_cb(n_code: int, w_param: int, l_param: int) -> int:
            if n_code >= 0:
                info = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                vk = int(info.vkCode)
                name = _VK_TO_NAME.get(vk)
                if w_param in (WM_KEYDOWN, WM_SYSKEYDOWN) and self._on_key_down is not None:
                    ch = None if name else self._vk_to_char(vk, int(info.scanCode))
                    if name is None and ch is None and (0x30 <= vk <= 0x5A):
                        name = chr(vk).lower()
                    try:
                        self._on_key_down(ch, name)
                    except Exception:
                        pass
                elif w_param in (WM_KEYUP, WM_SYSKEYUP) and self._on_key_up is not None:
                    if name:
                        try:
                            self._on_key_up(name)
                        except Exception:
                            pass
            return int(user32.CallNextHookEx(None, n_code, w_param, l_param))

        self._mouse_proc = HOOKPROC(_mouse_cb)
        self._kb_proc = HOOKPROC(_kb_cb)

        h_mouse = user32.SetWindowsHookExW(WH_MOUSE_LL, self._mouse_proc, None, 0)
        h_kb = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._kb_proc, None, 0)

        msg = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        self._ready.set()

        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            if h_mouse:
                user32.UnhookWindowsHookEx(h_mouse)
            if h_kb:
                user32.UnhookWindowsHookEx(h_kb)
            self._running = False

    def stop(self) -> None:
        tid = self._thread_id
        if tid:
            try:
                ctypes.windll.user32.PostThreadMessageW(tid, WM_QUIT, 0, 0)  # type: ignore[attr-defined]
            except Exception:
                pass
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        self._thread_id = 0
        self._running = False
