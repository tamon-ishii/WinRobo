"""GUI application bootstrap with pyside6-dark-theme, DPI awareness, and Win32 Named Mutex single-instance guard."""

from __future__ import annotations

import ctypes
import hashlib
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication
from pyside6_dark_theme import apply_dark_theme

from winrobo.config.settings import default_data_dir
from winrobo.gui.main_window import WinRoboMainWindow
from winrobo.gui.tray import build_tray_icon
from winrobo.vision.screen_capture import enable_dpi_awareness

ERROR_ALREADY_EXISTS = 183
SW_RESTORE = 9


def build_instance_mutex_name(data_dir: Path | None = None) -> str:
    resolved = str((Path(data_dir) if data_dir is not None else default_data_dir()).resolve()).lower()
    digest = hashlib.sha256(resolved.encode("utf-8")).hexdigest()[:12]
    return f"Local\\WinRobo_Instance_{digest}"


# Backward-compatible alias
build_instance_server_name = build_instance_mutex_name


def _restore_window_by_hwnd(hwnd: int) -> bool:
    if not hwnd:
        return False
    try:
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        if not user32.IsWindow(int(hwnd)):
            return False
        user32.ShowWindow(int(hwnd), SW_RESTORE)
        user32.BringWindowToTop(int(hwnd))
        user32.SetForegroundWindow(int(hwnd))
        return True
    except Exception:
        return False


class SingleInstanceGuard:
    """Zero-IPC single-instance guard using a Win32 Named Mutex and saved HWND restore."""

    def __init__(self, mutex_name: str, *, hwnd_file: Path | None = None) -> None:
        self.mutex_name = mutex_name
        self.hwnd_file = hwnd_file
        self._handle: int | None = None

    def acquire(self) -> bool:
        """Acquire the named mutex. Returns True if primary instance, False if already running."""
        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.SetLastError(0)
        handle = kernel32.CreateMutexW(None, False, self.mutex_name)
        last_err = kernel32.GetLastError()
        if not handle:
            return True
        if last_err == ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(ctypes.c_void_p(handle))
            return False
        self._handle = int(handle)
        return True

    def register_hwnd(self, hwnd: int) -> None:
        if self.hwnd_file is not None and hwnd:
            try:
                self.hwnd_file.parent.mkdir(parents=True, exist_ok=True)
                self.hwnd_file.write_text(str(int(hwnd)), encoding="utf-8")
            except OSError:
                pass

    def activate_existing(self) -> bool:
        """Restore and bring the existing instance window to the foreground via its saved HWND."""
        if self.hwnd_file is None or not self.hwnd_file.is_file():
            return False
        try:
            hwnd = int(self.hwnd_file.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            return False
        return _restore_window_by_hwnd(hwnd)

    def release(self) -> None:
        if self.hwnd_file is not None:
            try:
                self.hwnd_file.unlink(missing_ok=True)
            except OSError:
                pass
        if self._handle:
            try:
                kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
                kernel32.CloseHandle(ctypes.c_void_p(self._handle))
            except Exception:
                pass
            self._handle = None

    close = release


def run_gui(
    *,
    start_minimized: bool = False,
    data_dir: Path | None = None,
    entry_script: Path | None = None,
) -> int:
    enable_dpi_awareness()
    resolved_data = Path(data_dir) if data_dir is not None else default_data_dir()
    guard = SingleInstanceGuard(
        build_instance_mutex_name(resolved_data),
        hwnd_file=resolved_data / "instance.hwnd",
    )
    if not guard.acquire():
        guard.activate_existing()
        return 0

    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    apply_dark_theme(app)
    app.setWindowIcon(build_tray_icon())

    window = WinRoboMainWindow(data_dir=data_dir, entry_script=entry_script)
    guard.register_hwnd(int(window.winId()))
    app.aboutToQuit.connect(guard.release)

    if not start_minimized and not window.app_settings.start_minimized:
        window.show()
    return int(app.exec())
