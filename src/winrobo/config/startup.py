"""Windows Startup (HKCU Run) registration helper for tray-resident auto-launch."""

from __future__ import annotations

import sys
from pathlib import Path

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_VALUE_NAME = "WinRobo"


def build_startup_command(*, minimized: bool = True, entry_script: Path | None = None) -> str:
    is_compiled = bool(getattr(sys, "frozen", False)) or "__compiled__" in globals()
    flag = " --minimized" if minimized else ""
    if is_compiled:
        return f'"{sys.executable}"{flag}'
    script = entry_script or (Path(__file__).resolve().parent.parent.parent.parent / "main.py")
    return f'"{sys.executable}" "{script}"{flag}'


def is_startup_enabled() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_VALUE_NAME)
            return True
    except OSError:
        return False


def set_startup_enabled(
    enabled: bool, *, minimized: bool = True, entry_script: Path | None = None
) -> bool:
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE
    ) as key:
        if enabled:
            cmd = build_startup_command(minimized=minimized, entry_script=entry_script)
            winreg.SetValueEx(key, APP_VALUE_NAME, 0, winreg.REG_SZ, cmd)
            return True
        try:
            winreg.DeleteValue(key, APP_VALUE_NAME)
        except FileNotFoundError:
            pass
        return False
