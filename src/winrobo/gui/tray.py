"""Windows system tray icon and context menu for WinRobo."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon, QWidget

from winrobo.gui.icons import bind_action_icon

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


def get_app_icon_path(ext: str = "svg") -> Path:
    return _ASSETS_DIR / f"winrobo_icon.{ext.lstrip('.')}"


def build_tray_icon() -> QIcon:
    for ext in ("svg", "ico"):
        path = get_app_icon_path(ext)
        if path.is_file():
            icon = QIcon(str(path))
            if not icon.isNull():
                return icon
    try:
        from pyside6_dark_theme import create_app_badge_icon

        return create_app_badge_icon("WR")
    except Exception:
        pix = QPixmap(32, 32)
        pix.fill(QColor("#2b6cb0"))
        painter = QPainter(pix)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(pix.rect(), 0x0084, "WR")
        painter.end()
        return QIcon(pix)


class WinRoboTrayIcon(QSystemTrayIcon):
    show_requested = Signal()
    toggle_scheduler_requested = Signal()
    record_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(build_tray_icon(), parent)
        self.setToolTip("WinRobo - Windows 自動操作")

        self.menu = QMenu(parent)
        self.act_show = QAction("ウィンドウを表示", self.menu)
        self.act_pause = QAction("スケジューラを一時停止", self.menu)
        self.act_record = QAction("操作録画を開始", self.menu)
        self.act_quit = QAction("終了", self.menu)
        bind_action_icon(self.act_show, "btn_window.svg")
        bind_action_icon(self.act_pause, "btn_pause.svg")
        bind_action_icon(self.act_record, "btn_record.svg")
        bind_action_icon(self.act_quit, "btn_toggle.svg")

        self.act_show.triggered.connect(self.show_requested.emit)
        self.act_pause.triggered.connect(self.toggle_scheduler_requested.emit)
        self.act_record.triggered.connect(self.record_requested.emit)
        self.act_quit.triggered.connect(self.quit_requested.emit)

        self.menu.addAction(self.act_show)
        self.menu.addSeparator()
        self.menu.addAction(self.act_pause)
        self.menu.addAction(self.act_record)
        self.menu.addSeparator()
        self.menu.addAction(self.act_quit)

        self.setContextMenu(self.menu)
        self.activated.connect(self._on_activated)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self.show_requested.emit()

    def set_scheduler_paused(self, paused: bool) -> None:
        self.act_pause.setText("スケジューラを再開" if paused else "スケジューラを一時停止")
        bind_action_icon(self.act_pause, "btn_play.svg" if paused else "btn_pause.svg")

    def notify(self, title: str, message: str, *, is_error: bool = False) -> None:
        icon = (
            QSystemTrayIcon.MessageIcon.Warning
            if is_error
            else QSystemTrayIcon.MessageIcon.Information
        )
        try:
            self.showMessage(title, message, icon, 4000)
        except Exception:
            pass
