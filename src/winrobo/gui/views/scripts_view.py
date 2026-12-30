"""Script management and Python code editor view with non-blocking execution."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont, QKeySequence, QShortcut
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
from winrobo.gui.icons import bind_button_icon
from winrobo.scheduler.store import ScriptRecord, WorkspaceStore

if TYPE_CHECKING:
    from winrobo.scheduler.engine import SchedulerEngine

WINROBO_SNIPPETS: list[tuple[str, str]] = [
    ("アプリ起動 (with 構文)", 'with wr.app("notepad.exe", title="メモ帳", timeout=10.0) as win:\n    win.paste("Hello!")\n'),
    ("ウィンドウ取得", 'win = wr.window("タイトル", timeout=10.0)\nwin.focus()\n'),
    ("UIMap (ボタン一覧取得)", 'buttons = win.list_buttons()\nfor b in buttons:\n    print(b["label"], b["center"])\n'),
    ("クリック (自動/視覚フォールバック)", 'win.click("ボタン名", mode="auto", timeout=5.0)\n'),
    ("コンボボックス選択", 'win.select("コンボボックス名", "選択肢テキスト")\n'),
    ("チェックボックス / トグル ON/OFF", 'win.set_checked("オプション名", True)\n'),
    ("階層メニュー選択", 'win.menu_select("ファイル->エクスポート->CSV")\n'),
    ("ツリー展開＆選択", 'win.expand_tree("プロジェクト->src->main.py")\n'),
    ("スライダー値設定", 'win.set_slider("音量", 50)\n'),
    ("ファイルを開くダイアログ", 'win.open_file_dialog(r"C:\\work\\input.csv")\n'),
    ("画像テンプレートクリック", 'win.click_image(r"C:\\templates\\icon.png", threshold=0.85)\n'),
    ("複数候補の待機分岐", 'matched, elem = win.wait_for_any(["完了", "エラー"], timeout=10.0)\n'),
    ("暗号化シークレット取得 (DPAPI)", 'password = wr.get_secret("app_password") or ""\n'),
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
        self,
        code: str,
        runner: ScriptProcessRunner,
        *,
        scheduler: SchedulerEngine | None = None,
        script_id: str | None = None,
        script_name: str = "Untitled",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._code = code
        self._runner = runner
        self._scheduler = scheduler
        self._script_id = script_id
        self._script_name = script_name

    def run(self) -> None:
        if self._scheduler is not None:
            res = self._scheduler.run_manual(
                self._code,
                script_id=self._script_id,
                script_name=self._script_name,
                log_callback=self.log_line.emit,
            )
        else:
            res = self._runner.run_code(self._code, log_callback=self.log_line.emit)
        self.finished_result.emit(res)

    def cancel(self) -> None:
        if self._scheduler is not None:
            self._scheduler.cancel_current()
        self._runner.cancel()


class ScriptsView(QWidget):
    log_emitted = Signal(str)
    scripts_changed = Signal()
    run_state_changed = Signal(bool)
    inspector_requested = Signal()

    def __init__(
        self,
        store: WorkspaceStore,
        *,
        entry_script: Path | None = None,
        scheduler: SchedulerEngine | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self._scheduler = scheduler
        self._runner = ScriptProcessRunner(entry_script=entry_script, data_dir=store.data_dir)
        self._worker: ScriptRunWorker | None = None
        self._current_script_id: str | None = None
        self._dirty = False
        self._suppress_dirty = False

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
        bind_button_icon(self.btn_new, "btn_new.svg")
        bind_button_icon(self.btn_delete, "btn_delete.svg")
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
        self.btn_check = QPushButton("構文チェック", right)
        self.btn_run = QPushButton("実行", right)
        self.btn_stop = QPushButton("緊急停止", right)
        self.btn_stop.setEnabled(False)
        bind_button_icon(self.btn_save, "btn_save.svg")
        bind_button_icon(self.btn_check, "btn_check.svg")
        bind_button_icon(self.btn_run, "btn_play.svg")
        bind_button_icon(self.btn_stop, "btn_stop.svg")

        self.btn_save.clicked.connect(self.save_current_script)
        self.btn_check.clicked.connect(self.check_syntax)
        self.btn_run.clicked.connect(self.run_current_script)
        self.btn_stop.clicked.connect(self.stop_execution)

        top_bar.addWidget(self.btn_save)
        top_bar.addWidget(self.btn_check)
        top_bar.addWidget(self.btn_run)
        top_bar.addWidget(self.btn_stop)
        right_layout.addLayout(top_bar)

        self.code_editor = QPlainTextEdit(right)
        self.code_editor.setFont(QFont("Consolas", 10))
        self.code_editor.setPlainText(DEFAULT_SCRIPT_TEMPLATE)
        self.code_editor.textChanged.connect(self._mark_dirty)
        self.name_edit.textChanged.connect(self._mark_dirty)
        self._highlighter = PythonSyntaxHighlighter(self.code_editor.document())
        right_layout.addWidget(self.code_editor, 1)

        snippet_bar = QHBoxLayout()
        snippet_bar.addWidget(QLabel("API スニペット:", right))
        self.snippet_combo = QComboBox(right)
        for label, snippet in WINROBO_SNIPPETS:
            self.snippet_combo.addItem(label, snippet)
        snippet_bar.addWidget(self.snippet_combo, 1)
        self.btn_insert_snippet = QPushButton("挿入", right)
        bind_button_icon(self.btn_insert_snippet, "btn_insert.svg")
        self.btn_insert_snippet.clicked.connect(self.insert_selected_snippet)
        snippet_bar.addWidget(self.btn_insert_snippet)
        self.btn_inspector = QPushButton("UI インスペクタ...", right)
        bind_button_icon(self.btn_inspector, "btn_inspect.svg")
        self.btn_inspector.clicked.connect(self.inspector_requested.emit)
        snippet_bar.addWidget(self.btn_inspector)
        right_layout.addLayout(snippet_bar)

        self.status_label = QLabel("待機中", right)
        right_layout.addWidget(self.status_label)
        splitter.addWidget(right)
        splitter.setSizes([240, 640])

        # Editor shortcuts: Ctrl+S (save), F5 (run)
        self._shortcut_save = QShortcut(QKeySequence("Ctrl+S"), self)
        self._shortcut_save.activated.connect(self.save_current_script)
        self._shortcut_run = QShortcut(QKeySequence("F5"), self)
        self._shortcut_run.activated.connect(self.run_current_script)

    @property
    def has_unsaved_changes(self) -> bool:
        return self._dirty

    def _mark_dirty(self) -> None:
        if self._suppress_dirty:
            return
        self._dirty = True
        if not self.status_label.text().startswith("* "):
            self.status_label.setText("* 未保存の変更があります")

    def _set_editor_content(self, name: str, code: str) -> None:
        self._suppress_dirty = True
        try:
            self.name_edit.setText(name)
            self.code_editor.setPlainText(code)
            self._dirty = False
        finally:
            self._suppress_dirty = False

    def check_syntax(self) -> bool:
        code = self.code_editor.toPlainText()
        try:
            ast.parse(code, filename=self.name_edit.text().strip() or "<script>")
            self.status_label.setText("構文チェック OK")
            self.log_emitted.emit("[check] 構文エラーはありません")
            return True
        except SyntaxError as exc:
            msg = f"構文エラー (行 {exc.lineno}): {exc.msg}"
            self.status_label.setText(msg)
            self.log_emitted.emit(f"[check] {msg}")
            return False

    def refresh_scripts(self) -> None:
        self.script_list.clear()
        for rec in self.store.list_scripts():
            item = QListWidgetItem(rec.name)
            item.setData(Qt.ItemDataRole.UserRole, rec.id)
            self.script_list.addItem(item)

    def _on_script_selected(
        self, current: QListWidgetItem | None, previous: QListWidgetItem | None
    ) -> None:
        if current is None:
            return
        if self._dirty and self.isVisible() and previous is not None and current is not previous:
            ans = QMessageBox.question(
                self,
                "未保存の変更",
                "現在のスクリプトに未保存の変更があります。破棄して切り替えますか？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                self.script_list.blockSignals(True)
                self.script_list.setCurrentItem(previous)
                self.script_list.blockSignals(False)
                return
        sid = current.data(Qt.ItemDataRole.UserRole)
        rec = self.store.get_script(sid)
        if rec is not None:
            self._current_script_id = rec.id
            self._set_editor_content(rec.name, rec.code)

    def new_script(self) -> None:
        self._current_script_id = None
        self._set_editor_content("NewScript", DEFAULT_SCRIPT_TEMPLATE)
        self.script_list.clearSelection()

    def insert_selected_snippet(self) -> None:
        snippet = self.snippet_combo.currentData()
        if snippet:
            self.code_editor.insertPlainText(str(snippet))

    def load_generated_script(self, name: str, code: str) -> ScriptRecord:
        rec = self.store.save_script(name, code)
        self._current_script_id = rec.id
        self._set_editor_content(rec.name, rec.code)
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
            self._set_editor_content(last.name, last.code)
            self.refresh_scripts()
            self.status_label.setText(f"{len(imported)} 件のスクリプトを追加しました: {last.name}")
            self.scripts_changed.emit()
        return imported

    def save_current_script(self) -> ScriptRecord | None:
        name = self.name_edit.text().strip() or "Untitled"
        code = self.code_editor.toPlainText()
        rec = self.store.save_script(name, code, script_id=self._current_script_id)
        self._current_script_id = rec.id
        self._dirty = False
        self.refresh_scripts()
        self.status_label.setText(f"保存しました: {rec.name}")
        self.scripts_changed.emit()
        return rec

    def delete_current_script(self) -> None:
        if not self._current_script_id:
            return
        self.store.delete_script(self._current_script_id)
        self._current_script_id = None
        self._set_editor_content("", DEFAULT_SCRIPT_TEMPLATE)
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
        script_name = self.name_edit.text().strip() or "Untitled"
        self.log_emitted.emit(f"[manual] スクリプト実行開始: {script_name}")

        self._worker = ScriptRunWorker(
            code,
            self._runner,
            scheduler=self._scheduler,
            script_id=self._current_script_id,
            script_name=script_name,
            parent=self,
        )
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
