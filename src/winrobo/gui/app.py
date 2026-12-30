"""GUI application bootstrap with pyside6-dark-theme, DPI awareness, and single-instance guard."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Callable

from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication
from pyside6_dark_theme import apply_dark_theme

from winrobo.config.settings import default_data_dir
from winrobo.gui.main_window import WinRoboMainWindow
from winrobo.gui.tray import build_tray_icon
from winrobo.vision.screen_capture import enable_dpi_awareness


def build_instance_server_name(data_dir: Path | None = None) -> str:
    resolved = str((Path(data_dir) if data_dir is not None else default_data_dir()).resolve()).lower()
    digest = hashlib.sha256(resolved.encode("utf-8")).hexdigest()[:12]
    return f"WinRobo_Instance_{digest}"


class SingleInstanceGuard:
    """Prevents duplicate tray instances and activates the running window on re-launch."""

    def __init__(self, server_name: str) -> None:
        self.server_name = server_name
        self._server: QLocalServer | None = None

    def try_notify_existing(self, timeout_ms: int = 300) -> bool:
        sock = QLocalSocket()
        sock.connectToServer(self.server_name)
        if not sock.waitForConnected(timeout_ms):
            return False
        sock.write(b"SHOW\n")
        sock.flush()
        sock.waitForBytesWritten(timeout_ms)
        sock.disconnectFromServer()
        return True

    def start_listening(self, on_activate: Callable[[], None]) -> bool:
        QLocalServer.removeServer(self.server_name)
        server = QLocalServer()
        if not server.listen(self.server_name):
            return False

        def _handle_connection() -> None:
            while server.hasPendingConnections():
                conn = server.nextPendingConnection()
                if conn is None:
                    continue
                conn.waitForReadyRead(200)
                conn.readAll()
                conn.disconnectFromServer()
                conn.deleteLater()
                on_activate()

        server.newConnection.connect(_handle_connection)
        self._server = server
        return True

    def close(self) -> None:
        if self._server is not None:
            self._server.close()
            QLocalServer.removeServer(self.server_name)
            self._server = None


def run_gui(
    *,
    start_minimized: bool = False,
    data_dir: Path | None = None,
    entry_script: Path | None = None,
) -> int:
    enable_dpi_awareness()
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    guard = SingleInstanceGuard(build_instance_server_name(data_dir))
    if guard.try_notify_existing():
        return 0

    apply_dark_theme(app)
    app.setWindowIcon(build_tray_icon())

    window = WinRoboMainWindow(data_dir=data_dir, entry_script=entry_script)
    guard.start_listening(window.show_and_raise)
    app.aboutToQuit.connect(guard.close)

    if not start_minimized and not window.app_settings.start_minimized:
        window.show()
    return int(app.exec())
