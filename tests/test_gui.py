"""Comprehensive GUI interaction tests covering menus, dialogs, tabs, triggers, and tray."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QApplication, QDialog
from pyside6_base_main_window import ThemeMode
from pyside6_dark_theme import ThemeSettingsDialog, apply_dark_theme

from winrobo.gui.main_window import WinRoboMainWindow


def _get_app() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
        apply_dark_theme(app)
    return app


def test_main_window_menus_dialogs_and_theme_switching(tmp_path: Path, monkeypatch) -> None:
    app = _get_app()
    win = WinRoboMainWindow(data_dir=tmp_path, start_scheduler=True)
    try:
        # 1. Verify all 6 tabs + robot icon + bound SVG tab icons
        assert win.tabs.count() == 6
        assert not win.windowIcon().isNull()
        assert not win.tray.icon().isNull()
        for i in range(win.tabs.count()):
            assert not win.tabs.tabIcon(i).isNull(), f"Tab {i} missing SVG icon"

        # 2. Trigger every theme mode action via the actual menu bar submenu
        theme_actions_triggered = 0
        for top_action in win.menuBar().actions():
            menu = top_action.menu()
            if menu is None:
                continue
            for sub in menu.actions():
                submenu = sub.menu()
                if submenu is not None and ("theme" in sub.text().lower() or "テーマ" in sub.text()):
                    count = len(submenu.actions())
                    for idx in range(count):
                        actions = submenu.actions()
                        if idx >= len(actions):
                            break
                        act = actions[idx]
                        if act.isEnabled() and not act.isSeparator():
                            act.trigger()
                            app.processEvents()
                            theme_actions_triggered += 1
        assert theme_actions_triggered >= 3

        # 3. Verify Dark -> Light -> Dark recolors tab SVG icons dynamically
        win.set_theme(ThemeMode.DARK)
        dark_key = win.tabs.tabIcon(0).cacheKey()
        win.set_theme(ThemeMode.LIGHT)
        light_key = win.tabs.tabIcon(0).cacheKey()
        assert dark_key != light_key, "Tab SVG icon did not recolor on theme change"
        win.set_theme(ThemeMode.DARK)

        # 4. Verify ThemeSettingsDialog constructs, switches presets, and closes cleanly
        assert win.dark_theme_manager is not None
        dlg = ThemeSettingsDialog(win.dark_theme_manager, parent=win, show_app_icon_option=False)
        dlg.show()
        app.processEvents()
        dlg.close()

        # 5. Verify Help -> Copy AI Manual & Licenses dialog
        win.copy_ai_manual_to_clipboard()
        assert "WinRobo AI スクリプト実装マニュアル" in app.clipboard().text()

        opened_dialogs: list[QDialog] = []
        monkeypatch.setattr(QDialog, "exec", lambda self: (opened_dialogs.append(self), 1)[1])
        win.show_licenses_dialog()
        assert len(opened_dialogs) == 1

        # 6. Close event hides to tray instead of quitting
        ev = QCloseEvent()
        win.closeEvent(ev)
        assert ev.isAccepted() is False

        # 7. Tray pause/resume toggle
        win.toggle_scheduler_pause()
        assert win.scheduler.is_paused is True
        assert "再開" in win.tray.act_pause.text()
        win.toggle_scheduler_pause()
        assert win.scheduler.is_paused is False
        assert "一時停止" in win.tray.act_pause.text()
        win._on_emergency_stop()
        assert win.scheduler.is_paused
        assert "再開" in win.tray.act_pause.text()
        from PySide6.QtWidgets import QMessageBox

        warnings = []

        def decline(*args):
            warnings.append(args[2])
            return QMessageBox.StandardButton.Cancel

        monkeypatch.setattr(QMessageBox, "warning", decline)
        win.scripts_view.code_editor.setPlainText("import subprocess\nsubprocess.run([])")
        win.scripts_view.run_current_script()
        assert "subprocess.run" in warnings[0]
        assert win.scripts_view.btn_run.isEnabled()
    finally:
        win._force_quit = True
        win.failsafe.stop()
        win.mcp_view.shutdown()
        win.scheduler.stop()
        win.tray.hide()
        win.close()
        app.processEvents()


def test_all_views_buttons_triggers_and_logs(tmp_path: Path) -> None:
    app = _get_app()
    win = WinRoboMainWindow(data_dir=tmp_path, start_scheduler=True)
    try:
        # --- ScriptsView: new, snippet insert, save, delete, async run ---
        win.scripts_view.new_script()
        for idx in range(win.scripts_view.snippet_combo.count()):
            win.scripts_view.snippet_combo.setCurrentIndex(idx)
            win.scripts_view.insert_selected_snippet()
        assert "save_file_dialog" in win.scripts_view.code_editor.toPlainText()

        win.scripts_view.name_edit.setText("DemoScript")
        win.scripts_view.code_editor.setPlainText("import winrobo as wr\nprint('GUI_RUN_OK')\n")
        rec = win.scripts_view.save_current_script()
        assert rec is not None
        assert win.schedule_view.script_combo.count() == 1

        # Run script asynchronously and wait for completion
        done_states: list[bool] = []
        win.scripts_view.run_state_changed.connect(done_states.append)
        win.scripts_view.run_current_script()
        deadline = time.monotonic() + 15.0
        while (True not in done_states or False not in done_states) and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.05)
        assert done_states == [True, False]
        assert "GUI_RUN_OK" in win.logs_view.log_console.toPlainText()

        # --- RecorderView: start, pause, resume, stop, send to editor ---
        win.recorder_view.start_recording(attach_hooks=False)
        win.recorder_view._recorder.record_key_press(char="a")
        win.recorder_view.toggle_pause()
        assert win.recorder_view._recorder.record_key_press(char="b") is None
        win.recorder_view.toggle_pause()
        win.recorder_view._recorder.record_key_press(char="c")
        code = win.recorder_view.stop_recording()
        assert "type_text('ac')" in code
        win.recorder_view.name_edit.setText("RecTest")
        win.recorder_view._send_to_editor()
        assert win.scripts_view.name_edit.text() == "RecTest"

        # --- ScheduleView: all 4 trigger types (time[cron/interval/date], window, file, hotkey) ---
        sv = win.schedule_view
        sv.refresh()
        assert sv.script_combo.count() >= 2

        # 1) time / cron
        sv.trigger_type_combo.setCurrentText("time")
        sv.kind_combo.setCurrentText("cron")
        sv.name_edit.setText("CronJob")
        sv.spec_edit.setText("0 9 * * *")
        assert sv.add_job() is not None

        # 2) time / interval
        sv.kind_combo.setCurrentText("interval")
        sv.interval_spin.setValue(300)
        sv.name_edit.setText("IntervalJob")
        assert sv.add_job() is not None

        # 3) window trigger
        sv.trigger_type_combo.setCurrentText("window")
        sv.name_edit.setText("WinJob")
        sv.spec_edit.setText("Notepad")
        assert sv.add_job() is not None

        # 4) file trigger
        sv.trigger_type_combo.setCurrentText("file")
        sv.name_edit.setText("FileJob")
        sv.spec_edit.setText(f"{tmp_path}|*.csv")
        assert sv.add_job() is not None

        # 5) hotkey trigger
        sv.trigger_type_combo.setCurrentText("hotkey")
        sv.name_edit.setText("HotkeyJob")
        sv.spec_edit.setText("<ctrl>+<alt>+8")
        assert sv.add_job() is not None

        assert sv.table.rowCount() == 5
        sv.table.selectRow(0)
        sv.toggle_selected_job()
        assert sv.table.item(0, 4).text() == "無効"
        sv.delete_selected_job()
        assert sv.table.rowCount() == 4

        # --- LogsView: debug capture PNG list & log clear ---
        dbg_dir = tmp_path / "debug_captures"
        dbg_dir.mkdir(exist_ok=True)
        (dbg_dir / "20261229_sample.png").write_bytes(b"PNG")
        win.logs_view.refresh_debug_captures()
        assert win.logs_view.debug_list.count() == 1
        win.logs_view.btn_clear.click()
        assert win.logs_view.log_console.toPlainText() == ""

        # --- SettingsView: offline toggle, save, theme dialog signal ---
        win.settings_view.chk_offline.setChecked(False)
        assert win.settings_view.btn_download.isEnabled() is True
        win.settings_view.chk_offline.setChecked(True)
        assert win.settings_view.btn_download.isEnabled() is False
        win.settings_view.ep_combo.setCurrentText("cpu")
        saved = win.settings_view.save_settings()
        assert saved.vision.execution_provider == "cpu"

        # Delete script button
        win.scripts_view.delete_current_script()

        # --- Drag-and-drop .py script import onto MainWindow ---
        py1 = tmp_path / "dropped_one.py"
        py2 = tmp_path / "dropped_two.py"
        txt = tmp_path / "ignored.txt"
        py1.write_text("import winrobo as wr\nprint('ONE')\n", encoding="utf-8")
        py2.write_text("import winrobo as wr\nprint('TWO')\n", encoding="utf-8")
        txt.write_text("not python", encoding="utf-8")

        # Reject non-.py drop
        mime_txt = QMimeData()
        mime_txt.setUrls([QUrl.fromLocalFile(str(txt))])
        drag_txt = QDragEnterEvent(
            QPointF(10, 10), Qt.DropAction.CopyAction, mime_txt, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
        )
        win.dragEnterEvent(drag_txt)
        assert drag_txt.isAccepted() is False

        # Accept and import multiple .py files
        mime_py = QMimeData()
        mime_py.setUrls([QUrl.fromLocalFile(str(py1)), QUrl.fromLocalFile(str(py2)), QUrl.fromLocalFile(str(txt))])
        drag_py = QDragEnterEvent(
            QPointF(10, 10), Qt.DropAction.CopyAction, mime_py, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
        )
        win.dragEnterEvent(drag_py)
        assert drag_py.isAccepted() is True

        drop_ev = QDropEvent(
            QPointF(10, 10), Qt.DropAction.CopyAction, mime_py, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
        )
        win.dropEvent(drop_ev)
        assert drop_ev.isAccepted() is True
        assert win.tabs.currentWidget() is win.scripts_view
        assert win.scripts_view.name_edit.text() == "dropped_two"
        saved_names = {s.name for s in win.workspace.list_scripts()}
        assert {"dropped_one", "dropped_two"}.issubset(saved_names)
        assert "ignored" not in saved_names
    finally:
        win._force_quit = True
        win.failsafe.stop()
        win.mcp_view.shutdown()
        win.scheduler.stop()
        win.tray.hide()
        win.close()
        app.processEvents()


def test_mcp_tab_connect_console_disconnect_and_prompt_script_generation(tmp_path: Path) -> None:
    app = _get_app()
    win = WinRoboMainWindow(data_dir=tmp_path, start_scheduler=False)
    try:
        mv = win.mcp_view
        win.tabs.setCurrentWidget(mv)

        # 1. Verify AI provider presets update the command field (AGY, Codex, Claude, Gemini, Custom)
        for provider_id, expected_cmd in (
            ("agy", "agy"),
            ("codex", "codex"),
            ("claude", "claude"),
            ("gemini", "gemini"),
        ):
            idx = mv.ai_combo.findData(provider_id)
            assert idx >= 0
            mv.ai_combo.setCurrentIndex(idx)
            assert mv.cmd_edit.text() == expected_cmd

        # 2. Verify MCP config copy to clipboard
        copied = mv.copy_mcp_config_to_clipboard()
        assert '"winrobo"' in copied
        assert '"--mcp"' in copied
        assert app.clipboard().text() == copied

        # 3. Create a mock AI CLI Python script supporting both interactive console & prompt generation
        mock_ai = tmp_path / "mock_ai_cli.py"
        mock_ai.write_text(
            "import sys\n"
            "if '--gen-mode' in sys.argv:\n"
            "    _prompt = sys.stdin.read()\n"
            "    print('Generated script:')\n"
            "    print('```python')\n"
            "    print('import winrobo as wr')\n"
            "    print(\"print('MCP_SCRIPT_OK')\")\n"
            "    print('```')\n"
            "    sys.exit(0)\n"
            "print('MOCK_AI_READY', flush=True)\n"
            "for line in sys.stdin:\n"
            "    s = line.strip()\n"
            "    if s == 'exit':\n"
            "        break\n"
            "    print(f'ECHO:{s}', flush=True)\n",
            encoding="utf-8",
        )

        # Configure Custom provider pointing to python + mock_ai_cli.py
        custom_idx = mv.ai_combo.findData("custom")
        mv.ai_combo.setCurrentIndex(custom_idx)
        mv.cmd_edit.setText(sys.executable)
        mv.args_edit.setText(f'"{mock_ai}"')
        mv.workdir_edit.setText(str(tmp_path))

        # 4. Connect and verify console output & interactive stdin/stdout
        assert mv.connect_ai() is True
        assert mv.is_connected is True
        assert mv.btn_connect.isEnabled() is False
        assert mv.btn_disconnect.isEnabled() is True
        assert (tmp_path / "winrobo_mcp.json").is_file()

        deadline = time.monotonic() + 5.0
        while "MOCK_AI_READY" not in mv.console_output.toPlainText() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.05)
        assert "MOCK_AI_READY" in mv.console_output.toPlainText()

        mv.console_input.setText("hello-ai")
        mv.send_console_input()
        deadline = time.monotonic() + 5.0
        while "ECHO:hello-ai" not in mv.console_output.toPlainText() and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.05)
        assert "ECHO:hello-ai" in mv.console_output.toPlainText()

        # 5. Generate script from prompt and apply it to ScriptsView
        mv.args_edit.setText(f'"{mock_ai}" --gen-mode')
        mv.script_name_edit.setText("PromptDemo")
        mv.prompt_edit.setPlainText("テスト用の WinRobo スクリプトを作成してください")

        gen_results: list[tuple[bool, str]] = []
        mv.script_generation_finished.connect(lambda ok, code: gen_results.append((ok, code)))
        assert mv.generate_script_from_prompt() is True

        deadline = time.monotonic() + 10.0
        while not gen_results and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.05)
        assert len(gen_results) == 1
        assert gen_results[0][0] is True
        assert "MCP_SCRIPT_OK" in gen_results[0][1]
        assert mv.btn_apply_script.isEnabled() is True

        assert mv.apply_generated_script() is True
        assert win.tabs.currentWidget() is win.scripts_view
        assert win.scripts_view.name_edit.text() == "PromptDemo"
        assert "MCP_SCRIPT_OK" in win.scripts_view.code_editor.toPlainText()

        # 6. Disconnect cleanly
        mv.disconnect_ai()
        assert mv.is_connected is False
        assert mv.btn_connect.isEnabled() is True
        assert mv.btn_disconnect.isEnabled() is False
        assert mv.btn_generate.isEnabled() is False
    finally:
        win._force_quit = True
        win.failsafe.stop()
        win.mcp_view.shutdown()
        win.scheduler.stop()
        win.tray.hide()
        win.close()
        app.processEvents()
