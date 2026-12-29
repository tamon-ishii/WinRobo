"""GUI application bootstrap with pyside6-dark-theme and DPI awareness."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication
from pyside6_dark_theme import apply_dark_theme

from winrobo.gui.main_window import WinRoboMainWindow
from winrobo.gui.tray import build_tray_icon
from winrobo.vision.screen_capture import enable_dpi_awareness


def run_gui(
    *,
    start_minimized: bool = False,
    data_dir: Path | None = None,
    entry_script: Path | None = None,
) -> int:
    enable_dpi_awareness()
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    apply_dark_theme(app)
    app.setWindowIcon(build_tray_icon())

    window = WinRoboMainWindow(data_dir=data_dir, entry_script=entry_script)
    if not start_minimized and not window.app_settings.start_minimized:
        window.show()
    return int(app.exec())
