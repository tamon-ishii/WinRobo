"""Script management and Python code editor view with non-blocking execution."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from winrobo.core.runner import ScriptProcessRunner, ScriptRunResult
from winrobo.gui.highlighter import PythonSyntaxHighlighter
from winrobo.scheduler.store import ScriptRecord, WorkspaceStore

WINROBO_SNIPPETS: list[tuple[str, str]] = [
    ("アプリ起動 (with 構文)", 'with wr.app("notepad.exe", title="メモ帳", timeout=10.0) as win:\n    win.paste("Hello!")\n'),
    ("ウィンドウ取得", 'win = wr.window("タイトル", timeout=10.0)\nwin.focus()\n'),
    ("クリック (自動/視覚フォールバック)", 'win.click("ボタン名", mode="auto", timeout=5.0)\n'),
    ("日本語ペースト入力", 'win.paste("テキスト", target="入力欄", clear=True)\n'),
    ("画面 OCR テキスト抽出", 'token = win.read_text(r"\\d{4}", timeout=5.0)\n'),
    ("ドラッグ＆ドロップ", 'win.drag("開始要素", "終了要素", duration=0.25)\n'),
    ("名前を付けて保存 (重複回避)", 'dest = wr.unique_path("C:/exports", "report", ".txt")\nwin.save_file_dialog(dest)\n'),
    ("リトライ実行", 'wr.retry(lambda: win.click("確定"), attempts=3, delay=0.5)\n'),
]

DEFAULT_SCRIPT_TEMPLATE = '''"""WinRobo automation script."""

import winrobo as wr

# Example:
# win = wr.window("メモ帳")
# win.type_text("Hello from WinRobo!")
print("WinRobo script ready")
'''


class ScriptRunWorker(QThread):
    log_line = Signal(str)
    finished_result = Signal(object)

    def __init__(
        self, code: str, runner: ScriptProcessRunner, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._code = code
        self._runner = runner

    def run(self) -> None:
        res = self._runner.run_code(self._code, log_callback=self.log_line.emit)
        self.finished_result.emit(res)

    def cancel(self) -> None:
        self._runner.cancel()


class ScriptsView(QWidget):
    log_emitted = Signal(str)
    scripts_changed = Signal()
    run_state_changed = Signal(bool)

    def __init__(
        self,
        store: WorkspaceStore,
        *,
        entry_script: Path | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self._runner = ScriptProcessRunner(entry_script=entry_script)
        self._worker: ScriptRunWorker | None = None
        self._current_script_id: str | None = None

        self._build_ui()
        self.refresh_scripts()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        splitter = QSplitter(Qt.Orientation.Horizontal, self)
        layout.addWidget(splitter)

        # Left pane: script list
        left = QWidget(self)
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(QLabel("スクリプト一覧", left))
        self.script_list = QListWidget(left)
        self.script_list.currentItemChanged.connect(self._on_script_selected)
        left_layout.addWidget(self.script_list)

        list_btns = QHBoxLayout()
        self.btn_new = QPushButton("新規作成", left)
        self.btn_delete = QPushButton("削除", left)
        self.btn_new.clicked.connect(self.new_script)
        self.btn_delete.clicked.connect(self.delete_current_script)
        list_btns.addWidget(self.btn_new)
        list_btns.addWidget(self.btn_delete)
        left_layout.addLayout(list_btns)
        splitter.addWidget(left)

        # Right pane: editor & run controls
        right = QWidget(self)
        right_layout = QVBoxLayout(right)

        top_bar = QHBoxLayout()
        top_bar.addWidget(QLabel("名前:", right))
        self.name_edit = QLineEdit(right)
        self.name_edit.setPlaceholderText("スクリプト名")
        top_bar.addWidget(self.name_edit, 1)

        self.btn_save = QPushButton("保存", right)
        self.btn_run = QPushButton("実行", right)
        self.btn_stop = QPushButton("緊急停止", right)
        self.btn_stop.setEnabled(False)

        self.btn_save.clicked.connect(self.save_current_script)
        self.btn_run.clicked.connect(self.run_current_script)
        self.btn_stop.clicked.connect(self.stop_execution)

        top_bar.addWidget(self.btn_save)
        top_bar.addWidget(self.btn_run)
        top_bar.addWidget(self.btn_stop)
        right_layout.addLayout(top_bar)

        self.code_editor = QPlainTextEdit(right)
        self.code_editor.setFont(QFont("Consolas", 10))
        self.code_editor.setPlainText(DEFAULT_SCRIPT_TEMPLATE)
        self._highlighter = PythonSyntaxHighlighter(self.code_editor.document())
        right_layout.addWidget(self.code_editor, 1)

        snippet_bar = QHBoxLayout()
        snippet_bar.addWidget(QLabel("API スニペット:", right))
        self.snippet_combo = QComboBox(right)
        for label, snippet in WINROBO_SNIPPETS:
            self.snippet_combo.addItem(label, snippet)
        snippet_bar.addWidget(self.snippet_combo, 1)
        self.btn_insert_snippet = QPushButton("挿入", right)
        self.btn_insert_snippet.clicked.connect(self.insert_selected_snippet)
        snippet_bar.addWidget(self.btn_insert_snippet)
        right_layout.addLayout(snippet_bar)

        self.status_label = QLabel("待機中", right)
        right_layout.addWidget(self.status_label)
        splitter.addWidget(right)
        splitter.setSizes([240, 640])

    def refresh_scripts(self) -> None:
        self.script_list.clear()
        for rec in self.store.list_scripts():
            item = QListWidgetItem(rec.name)
            item.setData(Qt.ItemDataRole.UserRole, rec.id)
            self.script_list.addItem(item)

    def _on_script_selected(
        self, current: QListWidgetItem | None, _previous: QListWidgetItem | None
    ) -> None:
        if current is None:
            return
        sid = current.data(Qt.ItemDataRole.UserRole)
        rec = self.store.get_script(sid)
        if rec is not None:
            self._current_script_id = rec.id
            self.name_edit.setText(rec.name)
            self.code_editor.setPlainText(rec.code)

    def new_script(self) -> None:
        self._current_script_id = None
        self.name_edit.setText("NewScript")
        self.code_editor.setPlainText(DEFAULT_SCRIPT_TEMPLATE)
        self.script_list.clearSelection()

    def insert_selected_snippet(self) -> None:
        snippet = self.snippet_combo.currentData()
        if snippet:
            self.code_editor.insertPlainText(str(snippet))

    def load_generated_script(self, name: str, code: str) -> ScriptRecord:
        rec = self.store.save_script(name, code)
        self._current_script_id = rec.id
        self.name_edit.setText(rec.name)
        self.code_editor.setPlainText(rec.code)
        self.refresh_scripts()
        self.scripts_changed.emit()
        return rec

    def import_script_files(self, paths: list[Path]) -> list[ScriptRecord]:
        """Import one or more .py files (e.g. from drag-and-drop) into the script store."""
        imported: list[ScriptRecord] = []
        for path in paths:
            p = Path(path)
            if not p.is_file() or p.suffix.lower() != ".py":
                continue
            code = p.read_text(encoding="utf-8", errors="replace")
            rec = self.store.save_script(p.stem, code)
            imported.append(rec)
            self.log_emitted.emit(f"[import] スクリプトを追加しました: {rec.name} ({p.name})")

        if imported:
            last = imported[-1]
            self._current_script_id = last.id
            self.name_edit.setText(last.name)
            self.code_editor.setPlainText(last.code)
            self.refresh_scripts()
            self.status_label.setText(f"{len(imported)} 件のスクリプトを追加しました: {last.name}")
            self.scripts_changed.emit()
        return imported

    def save_current_script(self) -> ScriptRecord | None:
        name = self.name_edit.text().strip() or "Untitled"
        code = self.code_editor.toPlainText()
        rec = self.store.save_script(name, code, script_id=self._current_script_id)
        self._current_script_id = rec.id
        self.refresh_scripts()
        self.status_label.setText(f"保存しました: {rec.name}")
        self.scripts_changed.emit()
        return rec

    def delete_current_script(self) -> None:
        if not self._current_script_id:
            return
        self.store.delete_script(self._current_script_id)
        self._current_script_id = None
        self.name_edit.clear()
        self.code_editor.setPlainText(DEFAULT_SCRIPT_TEMPLATE)
        self.refresh_scripts()
        self.scripts_changed.emit()

    def run_current_script(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        code = self.code_editor.toPlainText()
        if not code.strip():
            QMessageBox.warning(self, "WinRobo", "実行するコードが空です。")
            return
        self.btn_run.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.status_label.setText("実行中...")
        self.run_state_changed.emit(True)
        self.log_emitted.emit(f"[manual] スクリプト実行開始: {self.name_edit.text() or 'Untitled'}")

        self._worker = ScriptRunWorker(code, self._runner, self)
        self._worker.log_line.connect(self.log_emitted.emit)
        self._worker.finished_result.connect(self._on_run_finished)
        self._worker.start()

    def stop_execution(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self.status_label.setText("中断要求を送信中...")
            self.log_emitted.emit("[manual] 緊急停止シグナル送信")
            self._worker.cancel()

    def _on_run_finished(self, result: ScriptRunResult) -> None:
        self.btn_run.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.run_state_changed.emit(False)
        if result.cancelled:
            self.status_label.setText("中断済み")
            self.log_emitted.emit("[manual] 実行が中断されました。")
        elif result.success:
            self.status_label.setText(f"完了 ({result.duration_ms}ms)")
            self.log_emitted.emit(f"[manual] 実行成功 ({result.duration_ms}ms)")
        else:
            self.status_label.setText(f"エラー: {result.error}")
            self.log_emitted.emit(f"[manual] 実行失敗: {result.error}")
