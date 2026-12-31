"""MCP & AI CLI console view for connecting common AI CLIs and generating WinRobo scripts."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QProcess, QProcessEnvironment, Signal
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget

from winrobo.config.settings import AppSettings, SettingsManager
from winrobo.gui.icons import bind_button_icon
from winrobo.gui.views.ui_mcp_view import Ui_McpView
from winrobo.mcp_client import (
    AI_PROVIDER_PRESETS,
    build_interactive_invocation,
    build_prompt_invocation,
    build_script_generation_prompt,
    build_winrobo_mcp_config,
    extract_python_script,
    get_provider_preset,
    resolve_ai_command,
    strip_ansi,
    validate_python_script,
    write_winrobo_mcp_config,
)
from winrobo.scheduler.store import WorkspaceStore


class McpView(QWidget):
    """Tab view for launching AI CLIs (AGY, Codex, Claude, Gemini, Custom) with MCP and prompt-to-script."""

    log_emitted = Signal(str)
    script_generated = Signal(str, str)
    connection_changed = Signal(bool)
    script_generation_finished = Signal(bool, str)

    def __init__(
        self,
        store: WorkspaceStore,
        settings_manager: SettingsManager,
        settings: AppSettings,
        *,
        entry_script: Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.settings_manager = settings_manager
        self.settings = settings
        self._entry_script = entry_script

        self._connected = False
        self._active_mcp_config_path: Path | None = None
        self._console_proc: QProcess | None = None
        self._gen_proc: QProcess | None = None
        self._gen_stdout_chunks: list[str] = []
        self._gen_cancelled = False
        self._last_generated_code: str = ""
        self._suppress_provider_change = False

        self._build_ui()
        self.load_from_settings(settings)

    def _build_ui(self) -> None:
        self.ui = Ui_McpView()
        self.ui.setupUi(self)

        self.ai_combo = self.ui.ai_combo
        self.cmd_edit = self.ui.cmd_edit
        self.args_edit = self.ui.args_edit
        self.workdir_edit = self.ui.workdir_edit
        self.btn_browse_workdir = self.ui.btn_browse_workdir
        self.btn_copy_mcp_config = self.ui.btn_copy_mcp_config
        self.chk_auto_mcp = self.ui.chk_auto_mcp
        self.btn_connect = self.ui.btn_connect
        self.btn_disconnect = self.ui.btn_disconnect
        self.status_label = self.ui.status_label

        self.script_name_edit = self.ui.script_name_edit
        self.chk_include_manual = self.ui.chk_include_manual
        self.chk_auto_apply = self.ui.chk_auto_apply
        self.prompt_edit = self.ui.prompt_edit
        self.btn_generate = self.ui.btn_generate
        self.btn_cancel_generate = self.ui.btn_cancel_generate
        self.btn_apply_script = self.ui.btn_apply_script
        self.gen_status_label = self.ui.gen_status_label

        self.console_output = self.ui.console_output
        self.console_input = self.ui.console_input
        self.btn_send_console = self.ui.btn_send_console
        self.btn_clear_console = self.ui.btn_clear_console

        self.ui.main_splitter.setSizes([230, 320])

        bind_button_icon(self.btn_connect, "btn_connect.svg")
        bind_button_icon(self.btn_disconnect, "btn_disconnect.svg")
        bind_button_icon(self.btn_copy_mcp_config, "btn_copy.svg")
        bind_button_icon(self.btn_generate, "btn_sparkles.svg")
        bind_button_icon(self.btn_cancel_generate, "btn_stop.svg")
        bind_button_icon(self.btn_apply_script, "btn_insert.svg")
        bind_button_icon(self.btn_send_console, "btn_send.svg")
        bind_button_icon(self.btn_clear_console, "btn_clear.svg")

        for preset in AI_PROVIDER_PRESETS:
            self.ai_combo.addItem(preset.display_name, preset.id)

        self.ai_combo.currentIndexChanged.connect(self._on_provider_changed)
        self.btn_browse_workdir.clicked.connect(self._browse_working_dir)
        self.btn_copy_mcp_config.clicked.connect(self.copy_mcp_config_to_clipboard)
        self.btn_connect.clicked.connect(self.connect_ai)
        self.btn_disconnect.clicked.connect(self.disconnect_ai)

        self.btn_generate.clicked.connect(self.generate_script_from_prompt)
        self.btn_cancel_generate.clicked.connect(self.cancel_generation)
        self.btn_apply_script.clicked.connect(self.apply_generated_script)

        self.btn_send_console.clicked.connect(self.send_console_input)
        self.console_input.returnPressed.connect(self.send_console_input)
        self.btn_clear_console.clicked.connect(self.console_output.clear)

    @property
    def is_connected(self) -> bool:
        return self._connected

    @property
    def last_generated_code(self) -> str:
        return self._last_generated_code

    def current_provider_id(self) -> str:
        data = self.ai_combo.currentData()
        return str(data) if data else "custom"

    def load_from_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        mcp = settings.mcp
        self._suppress_provider_change = True
        try:
            idx = self.ai_combo.findData(mcp.provider)
            if idx >= 0:
                self.ai_combo.setCurrentIndex(idx)
            preset = get_provider_preset(self.current_provider_id())
            self.cmd_edit.setText(mcp.command or preset.default_command)
            self.args_edit.setText(mcp.extra_args)
            self.workdir_edit.setText(mcp.working_dir)
            self.chk_auto_mcp.setChecked(mcp.auto_mcp_config)
            self.chk_include_manual.setChecked(mcp.include_ai_manual)
            self.chk_auto_apply.setChecked(mcp.auto_apply_script)
        finally:
            self._suppress_provider_change = False

    def _persist_mcp_settings(self) -> None:
        mcp = self.settings.mcp
        mcp.provider = self.current_provider_id()
        mcp.command = self.cmd_edit.text().strip()
        mcp.extra_args = self.args_edit.text().strip()
        mcp.working_dir = self.workdir_edit.text().strip()
        mcp.auto_mcp_config = self.chk_auto_mcp.isChecked()
        mcp.include_ai_manual = self.chk_include_manual.isChecked()
        mcp.auto_apply_script = self.chk_auto_apply.isChecked()
        try:
            self.settings_manager.save(self.settings)
        except OSError:
            pass

    def _on_provider_changed(self, _index: int) -> None:
        if self._suppress_provider_change:
            return
        preset = get_provider_preset(self.current_provider_id())
        if preset.default_command:
            self.cmd_edit.setText(preset.default_command)
        self._persist_mcp_settings()

    def _browse_working_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            "作業フォルダを選択",
            self.workdir_edit.text().strip() or str(Path.cwd()),
        )
        if chosen:
            self.workdir_edit.setText(chosen)
            self._persist_mcp_settings()

    def _append_console(self, text: str) -> None:
        cleaned = strip_ansi(text)
        if not cleaned:
            return
        self.console_output.appendPlainText(cleaned.rstrip("\r\n"))

    def _build_process_env(self) -> QProcessEnvironment:
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        env.insert("PYTHONUTF8", "1")
        env.insert("WINROBO_DATA_DIR", str(self.store.data_dir.resolve()))
        if self._active_mcp_config_path is not None:
            env.insert("WINROBO_MCP_CONFIG", str(self._active_mcp_config_path))
        return env

    def _set_connected_ui(self, connected: bool) -> None:
        self._connected = connected
        self.btn_connect.setEnabled(not connected)
        self.btn_disconnect.setEnabled(connected)
        self.ai_combo.setEnabled(not connected)
        self.cmd_edit.setEnabled(not connected)
        self.args_edit.setEnabled(not connected)
        self.workdir_edit.setEnabled(not connected)
        self.btn_browse_workdir.setEnabled(not connected)
        self.chk_auto_mcp.setEnabled(not connected)
        self.console_input.setEnabled(connected)
        self.btn_send_console.setEnabled(connected)
        is_generating = self._gen_proc is not None and self._gen_proc.state() != QProcess.ProcessState.NotRunning
        self.btn_generate.setEnabled(connected and not is_generating)

    def copy_mcp_config_to_clipboard(self) -> str:
        cfg = build_winrobo_mcp_config(
            entry_script=self._entry_script,
            data_dir=self.store.data_dir,
        )
        text = json.dumps(cfg, ensure_ascii=False, indent=2)
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.clipboard().setText(text)
        self._append_console("[mcp] WinRobo MCP サーバー設定 JSON をクリップボードにコピーしました。")
        self.log_emitted.emit("[mcp] WinRobo MCP サーバー設定 JSON をクリップボードにコピーしました")
        return text

    def connect_ai(self) -> bool:
        """Connect to the selected AI CLI and launch its console session."""
        if self._connected:
            return True

        provider_id = self.current_provider_id()
        preset = get_provider_preset(provider_id)
        raw_cmd = self.cmd_edit.text().strip() or preset.default_command
        if not raw_cmd:
            self.status_label.setText("状態: コマンドを入力してください")
            self._append_console("[mcp] エラー: 起動する AI CLI コマンドが空です。")
            return False

        resolved = resolve_ai_command(raw_cmd)
        if resolved is None:
            self.status_label.setText(f"状態: コマンド未検出 ({raw_cmd})")
            self._append_console(
                f"[mcp] エラー: コマンド '{raw_cmd}' が見つかりません。PATH またはフルパスを確認してください。"
            )
            self.log_emitted.emit(f"[mcp] 接続失敗: コマンド '{raw_cmd}' が見つかりません")
            return False

        self._persist_mcp_settings()

        if self.chk_auto_mcp.isChecked():
            self._active_mcp_config_path = write_winrobo_mcp_config(
                self.store.data_dir,
                entry_script=self._entry_script,
                data_dir=self.store.data_dir,
            )
            self._append_console(f"[mcp] WinRobo MCP 設定を出力しました: {self._active_mcp_config_path}")
        else:
            self._active_mcp_config_path = None

        prog, args = build_interactive_invocation(
            provider_id,
            resolved,
            extra_args=self.args_edit.text(),
            mcp_config_path=self._active_mcp_config_path,
        )

        proc = QProcess(self)
        proc.setProcessEnvironment(self._build_process_env())
        workdir = self.workdir_edit.text().strip()
        if workdir and Path(workdir).is_dir():
            proc.setWorkingDirectory(workdir)

        proc.readyReadStandardOutput.connect(self._on_console_stdout)
        proc.readyReadStandardError.connect(self._on_console_stderr)
        proc.finished.connect(self._on_console_finished)
        proc.errorOccurred.connect(self._on_console_error)

        self._console_proc = proc
        self._append_console(f"[mcp] 起動中 ({preset.display_name}): {prog} {' '.join(args)}".strip())
        proc.start(prog, args)
        if not proc.waitForStarted(3000):
            err = proc.errorString()
            self._console_proc = None
            self.status_label.setText(f"状態: 起動失敗 ({err})")
            self._append_console(f"[mcp] 起動失敗: {err}")
            self.log_emitted.emit(f"[mcp] {preset.display_name} の起動に失敗しました: {err}")
            return False

        pid = proc.processId()
        self._set_connected_ui(True)
        self.status_label.setText(f"状態: 接続済み ({preset.display_name} / PID: {pid})")
        self.log_emitted.emit(f"[mcp] {preset.display_name} に接続しました (PID: {pid})")
        self.connection_changed.emit(True)
        return True

    def disconnect_ai(self) -> None:
        """Terminate any active AI CLI console or generation process and disconnect."""
        self.cancel_generation()
        self._stop_process(self._console_proc)
        self._console_proc = None
        was_connected = self._connected
        self._set_connected_ui(False)
        self.status_label.setText("状態: 未接続")
        if was_connected:
            self._append_console("[mcp] 切断しました。")
            self.log_emitted.emit("[mcp] AI CLI から切断しました")
            self.connection_changed.emit(False)

    def _stop_process(self, proc: QProcess | None) -> None:
        if proc is None:
            return
        try:
            proc.blockSignals(True)
            if proc.state() != QProcess.ProcessState.NotRunning:
                proc.terminate()
                if not proc.waitForFinished(500):
                    proc.kill()
                    proc.waitForFinished(500)
        except RuntimeError:
            pass

    def _on_console_stdout(self) -> None:
        if self._console_proc is None:
            return
        raw = bytes(self._console_proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        if raw:
            self._append_console(raw)

    def _on_console_stderr(self) -> None:
        if self._console_proc is None:
            return
        raw = bytes(self._console_proc.readAllStandardError()).decode("utf-8", errors="replace")
        if raw:
            self._append_console(raw)

    def _on_console_finished(self, exit_code: int, _exit_status: QProcess.ExitStatus) -> None:
        if not self._connected:
            return
        preset = get_provider_preset(self.current_provider_id())
        self._append_console(
            f"[mcp] 対話プロセス終了 (exit code: {exit_code})。プロンプトからのスクリプト生成は引き続き利用できます。"
        )
        self.status_label.setText(f"状態: 接続済み ({preset.display_name} / プロンプト待機)")

    def _on_console_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._append_console("[mcp] プロセスを起動できませんでした。")

    def send_console_input(self) -> None:
        """Send a line from console_input to the connected AI CLI stdin."""
        text = self.console_input.text()
        if not text.strip():
            return
        self.console_input.clear()
        self._append_console(f"> {text}")
        if self._console_proc is not None and self._console_proc.state() == QProcess.ProcessState.Running:
            self._console_proc.write((text + "\n").encode("utf-8"))
        else:
            self._append_console(
                "[mcp] 対話プロセスは終了しています。スクリプト生成欄からプロンプトを実行するか、再接続してください。"
            )

    def generate_script_from_prompt(self) -> bool:
        """Invoke the connected AI CLI to generate a WinRobo Python script from the user prompt."""
        if not self._connected:
            self.gen_status_label.setText("先に AI へ接続してください")
            return False
        if self._gen_proc is not None and self._gen_proc.state() != QProcess.ProcessState.NotRunning:
            return False

        user_prompt = self.prompt_edit.toPlainText().strip()
        if not user_prompt:
            self.gen_status_label.setText("プロンプトを入力してください")
            return False

        provider_id = self.current_provider_id()
        preset = get_provider_preset(provider_id)
        raw_cmd = self.cmd_edit.text().strip() or preset.default_command
        resolved = resolve_ai_command(raw_cmd)
        if resolved is None:
            self.gen_status_label.setText(f"コマンド未検出: {raw_cmd}")
            return False

        self._persist_mcp_settings()

        script_name = self.script_name_edit.text().strip() or "AI_Generated"
        full_prompt = build_script_generation_prompt(
            user_prompt,
            include_manual=self.chk_include_manual.isChecked(),
            script_name=script_name,
        )
        prog, args, stdin_payload = build_prompt_invocation(
            provider_id,
            resolved,
            full_prompt,
            extra_args=self.args_edit.text(),
            mcp_config_path=self._active_mcp_config_path,
        )

        self._gen_stdout_chunks = []
        self._gen_cancelled = False
        self.btn_generate.setEnabled(False)
        self.btn_cancel_generate.setEnabled(True)
        self.gen_status_label.setText("スクリプト生成中...")
        self._append_console(f"[generate] ({preset.display_name}) プロンプトからスクリプトを生成中...")
        self.log_emitted.emit(f"[mcp] スクリプト生成開始 ({preset.display_name}): {script_name}")

        proc = QProcess(self)
        proc.setProcessEnvironment(self._build_process_env())
        workdir = self.workdir_edit.text().strip()
        if workdir and Path(workdir).is_dir():
            proc.setWorkingDirectory(workdir)

        proc.readyReadStandardOutput.connect(self._on_gen_stdout)
        proc.readyReadStandardError.connect(self._on_gen_stderr)
        proc.finished.connect(self._on_gen_finished)

        self._gen_proc = proc
        proc.start(prog, args)
        if not proc.waitForStarted(3000):
            err = proc.errorString()
            self._gen_proc = None
            self.btn_generate.setEnabled(self._connected)
            self.btn_cancel_generate.setEnabled(False)
            self.gen_status_label.setText(f"生成起動失敗: {err}")
            self._append_console(f"[generate] 起動失敗: {err}")
            self.script_generation_finished.emit(False, "")
            return False

        if stdin_payload is not None:
            proc.write(stdin_payload.encode("utf-8"))
            proc.closeWriteChannel()
        return True

    def cancel_generation(self) -> None:
        if self._gen_proc is not None and self._gen_proc.state() != QProcess.ProcessState.NotRunning:
            self._gen_cancelled = True
            self._stop_process(self._gen_proc)
            self._gen_proc = None
            self.btn_generate.setEnabled(self._connected)
            self.btn_cancel_generate.setEnabled(False)
            self.gen_status_label.setText("生成を中断しました")
            self._append_console("[generate] スクリプト生成を中断しました。")

    def _on_gen_stdout(self) -> None:
        if self._gen_proc is None:
            return
        raw = bytes(self._gen_proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        if raw:
            self._gen_stdout_chunks.append(raw)
            self._append_console(raw)

    def _on_gen_stderr(self) -> None:
        if self._gen_proc is None:
            return
        raw = bytes(self._gen_proc.readAllStandardError()).decode("utf-8", errors="replace")
        if raw:
            self._append_console(raw)

    def _on_gen_finished(self, exit_code: int, _exit_status: QProcess.ExitStatus) -> None:
        self._gen_proc = None
        self.btn_generate.setEnabled(self._connected)
        self.btn_cancel_generate.setEnabled(False)

        if self._gen_cancelled:
            self.gen_status_label.setText("生成を中断しました")
            self.script_generation_finished.emit(False, "")
            return

        full_output = "".join(self._gen_stdout_chunks)
        extracted = extract_python_script(full_output)
        if not extracted:
            self.gen_status_label.setText(
                f"スクリプト抽出失敗 (exit code: {exit_code}) — コンソールを確認してください"
            )
            self._append_console("[generate] Python コードブロックを抽出できませんでした。")
            self.script_generation_finished.emit(False, "")
            return

        valid, err = validate_python_script(extracted)
        self._last_generated_code = extracted
        self.btn_apply_script.setEnabled(True)
        if valid:
            self.gen_status_label.setText("生成完了 (構文チェック OK) — 「エディタへ反映」で開けます")
            self._append_console("[generate] スクリプト生成完了 (構文チェック OK)。")
        else:
            self.gen_status_label.setText(f"生成完了 (構文警告: {err})")
            self._append_console(f"[generate] スクリプト生成完了 (構文警告: {err})。")

        self.log_emitted.emit("[mcp] プロンプトからスクリプトを生成しました")
        self.script_generation_finished.emit(True, extracted)

        if self.chk_auto_apply.isChecked():
            self.apply_generated_script()

    def apply_generated_script(self) -> bool:
        """Send the last generated script to the Scripts tab editor."""
        if not self._last_generated_code.strip():
            return False
        name = self.script_name_edit.text().strip() or "AI_Generated"
        self.script_generated.emit(name, self._last_generated_code)
        self.gen_status_label.setText(f"スクリプトエディタへ反映しました: {name}")
        return True

    def shutdown(self) -> None:
        """Cleanly terminate any running child processes on application exit."""
        self.disconnect_ai()
