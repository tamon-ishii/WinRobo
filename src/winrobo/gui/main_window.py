"""Main window inheriting pyside6_base_main_window.BaseMainWindow with dark theme and tray."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Signal
from PySide6.QtGui import QAction, QCloseEvent, QDragEnterEvent, QDropEvent, QFont, QIcon
from PySide6.QtWidgets import QApplication, QDialog, QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout
from pyside6_base_main_window import BaseMainWindow, SettingsStorage, ThemeMode
from pyside6_dark_theme import (
    SvgPictogramIcon,
    ThemeManager as DarkThemeManager,
    apply_dark_theme,
    apply_theme,
    derive_dark_colors,
    list_theme_presets,
    open_color_settings_dialog,
)

from winrobo.cli import get_ai_manual_text, get_third_party_licenses_text
from winrobo.config.settings import AppSettings, SettingsManager
from winrobo.core.failsafe import GlobalEmergencyStop
from winrobo.gui.icons import bind_action_icon, bind_button_icon
from winrobo.gui.inspector_dialog import UiInspectorDialog
from winrobo.gui.tray import WinRoboTrayIcon, build_tray_icon
from winrobo.gui.views.logs_view import LogsView
from winrobo.gui.views.recorder_view import RecorderView
from winrobo.gui.views.schedule_view import ScheduleView
from winrobo.gui.views.scripts_view import ScriptsView
from winrobo.gui.views.settings_view import SettingsView
from winrobo.scheduler.engine import SchedulerEngine
from winrobo.scheduler.store import RunHistoryRecord, WorkspaceStore

_TAB_ICONS_DIR = Path(__file__).resolve().parent.parent / "assets" / "icons"


def _load_tab_icon(filename: str) -> QIcon:
    path = _TAB_ICONS_DIR / filename
    if path.is_file():
        return SvgPictogramIcon(str(path))
    return QIcon()


def _winrobo_theme_applier(mode: ThemeMode) -> None:
    app = QApplication.instance()
    if app is None:
        return
    if mode == ThemeMode.LIGHT:
        light_presets = list_theme_presets(appearance="light")
        if light_presets:
            cfg = light_presets[0].config
            colors = derive_dark_colors(
                key_color=cfg.key_color,
                background_color=cfg.background_color,
                text_color=cfg.text_color,
                selection_color=cfg.selection_color,
            )
        else:
            colors = derive_dark_colors(
                key_color="#2563EB",
                background_color="#F8FAFC",
                text_color="#0F172A",
            )
        apply_theme(app, colors=colors)
    else:
        apply_dark_theme(app)


class WinRoboMainWindow(BaseMainWindow):
    scheduler_log_signal = Signal(str)
    scheduler_history_signal = Signal(object)
    emergency_stop_signal = Signal()

    def __init__(
        self,
        *,
        data_dir: Path | None = None,
        entry_script: Path | None = None,
        start_scheduler: bool = True,
    ) -> None:
        self.workspace = WorkspaceStore(data_dir=data_dir)
        self.settings_manager = SettingsManager(self.workspace.data_dir / "settings.json")
        self.app_settings: AppSettings = self.settings_manager.load()
        self._force_quit = False

        super().__init__(
            organization="WinRobo",
            application="WinRobo",
            storage=SettingsStorage.INI,
            ini_path=self.workspace.data_dir / "window.ini",
            theme_applier=_winrobo_theme_applier,
            use_qt_color_scheme=False,
        )

        self.setWindowTitle("WinRobo - Windows 自動操作")
        self.setWindowIcon(build_tray_icon())
        self.resize(1040, 700)
        self.setAcceptDrops(True)

        # Initialize pyside6-dark-theme ThemeManager (restores custom theme_config if saved)
        app = QApplication.instance()
        self.dark_theme_manager: DarkThemeManager | None = None
        if isinstance(app, QApplication):
            self.dark_theme_manager = DarkThemeManager(
                app,
                config_dict=self.app_settings.theme_config or None,
                apply_immediately=bool(self.app_settings.theme_config),
            )

        # Scheduler engine (bridge background thread callbacks to Qt signals)
        self.scheduler = SchedulerEngine(
            self.workspace,
            entry_script=entry_script,
            on_log=self.scheduler_log_signal.emit,
            on_history=self.scheduler_history_signal.emit,
        )

        # Central tabs with theme-adaptive SVG pictogram icons
        self.tabs = QTabWidget(self)
        self.tabs.setIconSize(QSize(18, 18))
        self.setCentralWidget(self.tabs)

        self.scripts_view = ScriptsView(
            self.workspace,
            entry_script=entry_script,
            scheduler=self.scheduler,
            parent=self,
        )
        self.recorder_view = RecorderView(parent=self)
        self.schedule_view = ScheduleView(self.workspace, self.scheduler, parent=self)
        self.logs_view = LogsView(self.workspace, parent=self)
        self.settings_view = SettingsView(self.settings_manager, self.app_settings, parent=self)

        self.tabs.addTab(self.scripts_view, "スクリプト")
        self.tabs.addTab(self.recorder_view, "操作録画")
        self.tabs.addTab(self.schedule_view, "スケジュール")
        self.tabs.addTab(self.logs_view, "実行ログ")
        self.tabs.addTab(self.settings_view, "設定")

        # Keep strong references and bind each SvgPictogramIcon via bind_tab()
        # so QTabWidget icons automatically recolor on theme changes
        self._tab_icons: list[QIcon] = []
        for page, icon_file in (
            (self.scripts_view, "tab_scripts.svg"),
            (self.recorder_view, "tab_recorder.svg"),
            (self.schedule_view, "tab_schedule.svg"),
            (self.logs_view, "tab_logs.svg"),
            (self.settings_view, "tab_settings.svg"),
        ):
            icon = _load_tab_icon(icon_file)
            self._tab_icons.append(icon)
            if isinstance(icon, SvgPictogramIcon):
                icon.bind_tab(self.tabs, page)
            else:
                idx = self.tabs.indexOf(page)
                if idx >= 0:
                    self.tabs.setTabIcon(idx, icon)

        # Wire inter-view signals
        self.scripts_view.log_emitted.connect(self.logs_view.append_log)
        self.scripts_view.scripts_changed.connect(self.schedule_view.refresh)
        self.scripts_view.inspector_requested.connect(self.open_ui_inspector_dialog)
        self.recorder_view.script_ready.connect(self._on_external_script_ready)
        self.settings_view.settings_saved.connect(self._on_settings_saved)
        self.settings_view.theme_dialog_requested.connect(self.open_theme_settings_dialog)
        self.scheduler_log_signal.connect(self.logs_view.append_log)
        self.scheduler_history_signal.connect(self._on_scheduler_history)
        self.emergency_stop_signal.connect(self._on_emergency_stop)

        # Global emergency stop hotkey (Ctrl+Alt+Esc)
        self.failsafe = GlobalEmergencyStop(self.emergency_stop_signal.emit)
        if start_scheduler:
            self.failsafe.start()

        # Menus leveraging BaseMainWindow
        file_menu = self.menuBar().addMenu("ファイル(&F)")
        act_hide = QAction("トレイに格納", self)
        bind_action_icon(act_hide, "btn_minimize_tray.svg")
        act_hide.triggered.connect(self.hide)
        act_quit = QAction("終了(&Q)", self)
        bind_action_icon(act_quit, "btn_toggle.svg")
        act_quit.triggered.connect(self.quit_application)
        file_menu.addAction(act_hide)
        file_menu.addSeparator()
        file_menu.addAction(act_quit)

        view_menu = self.menuBar().addMenu("表示(&V)")
        act_theme_dialog = QAction("テーマ＆カラー設定...", self)
        bind_action_icon(act_theme_dialog, "btn_palette.svg")
        act_theme_dialog.triggered.connect(self.open_theme_settings_dialog)
        view_menu.addAction(act_theme_dialog)
        self.attach_theme_menu(view_menu)
        self.attach_layout_menu(view_menu)

        tools_menu = self.menuBar().addMenu("ツール(&T)")
        act_inspector = QAction("UIMap / 画面インスペクタ...", self)
        bind_action_icon(act_inspector, "btn_inspect.svg")
        act_inspector.triggered.connect(self.open_ui_inspector_dialog)
        tools_menu.addAction(act_inspector)

        help_menu = self.menuBar().addMenu("ヘルプ(&H)")
        act_copy_manual = QAction("AI 用スクリプトマニュアルをコピー", self)
        bind_action_icon(act_copy_manual, "btn_copy.svg")
        act_copy_manual.triggered.connect(self.copy_ai_manual_to_clipboard)
        help_menu.addAction(act_copy_manual)
        act_licenses = QAction("ライセンス情報 (OSS)...", self)
        bind_action_icon(act_licenses, "btn_info.svg")
        act_licenses.triggered.connect(self.show_licenses_dialog)
        help_menu.addAction(act_licenses)

        # System tray icon
        self.tray = WinRoboTrayIcon(self)
        self.tray.show_requested.connect(self.show_and_raise)
        self.tray.toggle_scheduler_requested.connect(self.toggle_scheduler_pause)
        self.tray.record_requested.connect(self._start_recording_from_tray)
        self.tray.quit_requested.connect(self.quit_application)
        self.tray.show()

        self.finalize_setup()
        self.recorder_view.set_excluded_hwnd(int(self.winId()))

        if start_scheduler:
            self.scheduler.start()
            self.schedule_view.refresh()

    def _on_external_script_ready(self, name: str, code: str) -> None:
        self.scripts_view.load_generated_script(name, code)
        self.tabs.setCurrentWidget(self.scripts_view)

    def _on_settings_saved(self, settings: AppSettings) -> None:
        self.app_settings = settings

    def _on_scheduler_history(self, rec: RunHistoryRecord) -> None:
        self.logs_view.refresh_history()
        self.schedule_view.refresh()
        if rec.trigger_type != "manual" and not rec.skipped and not rec.success and not rec.cancelled:
            self.tray.notify(
                f"WinRobo ジョブ失敗: {rec.script_name}",
                rec.error or f"Exit code {rec.exit_code}",
                is_error=True,
            )

    def show_and_raise(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def toggle_scheduler_pause(self) -> None:
        if self.scheduler.is_paused:
            self.scheduler.resume()
            self.tray.set_scheduler_paused(False)
            self.logs_view.append_log("[scheduler] 再開しました")
        else:
            self.scheduler.pause()
            self.tray.set_scheduler_paused(True)
            self.logs_view.append_log("[scheduler] 一時停止しました")

    def _start_recording_from_tray(self) -> None:
        self.show_and_raise()
        self.tabs.setCurrentWidget(self.recorder_view)
        self.recorder_view.start_recording()

    def open_theme_settings_dialog(self) -> dict | None:
        app = QApplication.instance()
        target = self.dark_theme_manager if self.dark_theme_manager is not None else app
        if target is None:
            return None
        updated = open_color_settings_dialog(
            target,
            self,
            title="WinRobo - テーマ＆カラー設定",
            show_app_icon_option=False,
        )
        if updated is not None:
            self.app_settings.theme_config = dict(updated)
            self.settings_manager.save(self.app_settings)
            self.logs_view.append_log("[theme] テーマ＆カラー設定を更新・保存しました")
        return updated

    def open_ui_inspector_dialog(self) -> UiInspectorDialog:
        dlg = UiInspectorDialog(app_settings=self.app_settings, parent=self)
        dlg.snippet_selected.connect(self._on_inspector_snippet_selected)
        dlg.exec()
        return dlg

    def _on_inspector_snippet_selected(self, snippet: str) -> None:
        self.scripts_view.code_editor.insertPlainText(snippet)
        self.tabs.setCurrentWidget(self.scripts_view)

    def copy_ai_manual_to_clipboard(self) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.clipboard().setText(get_ai_manual_text())
            self.logs_view.append_log("[manual] AI スクリプト実装マニュアルをクリップボードにコピーしました")

    def show_licenses_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("WinRobo - ライセンス情報 (Third-Party OSS)")
        dlg.resize(760, 560)
        layout = QVBoxLayout(dlg)
        viewer = QPlainTextEdit(dlg)
        viewer.setReadOnly(True)
        viewer.setFont(QFont("Consolas", 9))
        viewer.setPlainText(get_third_party_licenses_text())
        layout.addWidget(viewer, 1)
        btn_close = QPushButton("閉じる", dlg)
        bind_button_icon(btn_close, "btn_clear.svg")
        btn_close.clicked.connect(dlg.accept)
        layout.addWidget(btn_close)
        dlg.exec()

    def _on_emergency_stop(self) -> None:
        self.scripts_view.stop_execution()
        self.scheduler.cancel_current()
        self.logs_view.append_log("[failsafe] 緊急停止ホットキー (Ctrl+Alt+Esc) を検知し実行を中断しました")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        mime = event.mimeData()
        if mime is not None and mime.hasUrls():
            if any(
                url.isLocalFile() and Path(url.toLocalFile()).suffix.lower() == ".py"
                for url in mime.urls()
            ):
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        mime = event.mimeData()
        if mime is None or not mime.hasUrls():
            event.ignore()
            return
        py_files = [
            Path(url.toLocalFile())
            for url in mime.urls()
            if url.isLocalFile() and Path(url.toLocalFile()).suffix.lower() == ".py"
        ]
        if not py_files:
            event.ignore()
            return
        imported = self.scripts_view.import_script_files(py_files)
        if imported:
            self.tabs.setCurrentWidget(self.scripts_view)
        event.acceptProposedAction()

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._force_quit and self.app_settings.minimize_to_tray_on_close:
            event.ignore()
            self.hide()
            return
        self.failsafe.stop()
        self.scheduler.stop()
        self.tray.hide()
        super().closeEvent(event)

    def quit_application(self) -> None:
        self._force_quit = True
        self.failsafe.stop()
        self.scripts_view.stop_execution()
        self.scheduler.stop()
        self.tray.hide()
        self.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()
