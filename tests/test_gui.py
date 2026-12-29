import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication
from pyside6_dark_theme import apply_dark_theme

from winrobo.gui.main_window import WinRoboMainWindow


def _get_app() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
        apply_dark_theme(app)
    return app


def test_main_window_tray_close_behavior_and_views(tmp_path: Path) -> None:
    app = _get_app()
    win = WinRoboMainWindow(data_dir=tmp_path, start_scheduler=True)
    try:
        # Verify BaseMainWindow + all 6 tabs + custom robot icon + SVG tab icons initialized
        assert win.tabs.count() == 6
        assert not win.windowIcon().isNull()
        assert not win.tray.icon().isNull()
        for i in range(win.tabs.count()):
            assert not win.tabs.tabIcon(i).isNull(), f"Tab {i} missing SVG icon"

        # Close event hides to tray instead of quitting
        ev = QCloseEvent()
        win.closeEvent(ev)
        assert ev.isAccepted() is False

        # Save script via ScriptsView and verify ScheduleView picks it up
        win.scripts_view.name_edit.setText("DemoScript")
        win.scripts_view.code_editor.setPlainText("import winrobo as wr\nprint('GUI_TEST_OK')\n")
        rec = win.scripts_view.save_current_script()
        assert rec is not None
        assert win.schedule_view.script_combo.count() == 1

        # Add schedule job via ScheduleView
        win.schedule_view.name_edit.setText("DailyDemo")
        job = win.schedule_view.add_job()
        assert job is not None
        assert win.schedule_view.table.rowCount() == 1

        # RecorderView -> ScriptsView signal integration
        win.recorder_view.start_recording(attach_hooks=False)
        win.recorder_view._recorder.record_key_press(char="x")
        code = win.recorder_view.stop_recording()
        assert "type_text('x')" in code
        win.recorder_view.name_edit.setText("RecTest")
        win.recorder_view._send_to_editor()
        assert win.scripts_view.name_edit.text() == "RecTest"

        # External AIView -> ScriptsView signal integration (paste + AST validation)
        win.ai_view.code_preview.setPlainText("```python\nimport winrobo as wr\nwr.sleep(0.1)\n```")
        win.ai_view.name_edit.setText("AITest")
        win.ai_view._apply_to_editor()
        assert win.scripts_view.name_edit.text() == "AITest"

        # SettingsView save
        win.settings_view.ep_combo.setCurrentText("cpu")
        saved_settings = win.settings_view.save_settings()
        assert saved_settings.vision.execution_provider == "cpu"

        # Tray pause/resume toggle
        win.toggle_scheduler_pause()
        assert win.scheduler.is_paused is True
        win.toggle_scheduler_pause()
        assert win.scheduler.is_paused is False

        # Theme switching (Dark -> Light -> Dark) must not crash AND must recolor tab SVG icons
        from pyside6_base_main_window import ThemeMode

        win.set_theme(ThemeMode.DARK)
        dark_key = win.tabs.tabIcon(0).cacheKey()
        win.set_theme(ThemeMode.LIGHT)
        light_key = win.tabs.tabIcon(0).cacheKey()
        assert dark_key != light_key, "Tab SVG icon did not recolor on theme change"
        win.set_theme(ThemeMode.DARK)
        win.set_theme(ThemeMode.SYSTEM)
    finally:
        win._force_quit = True
        win.scheduler.stop()
        win.tray.hide()
        win.close()
        app.processEvents()
