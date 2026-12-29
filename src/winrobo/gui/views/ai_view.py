"""External AI assistant integration view (manual export/copy + pasted script AST validation)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from winrobo.cli import get_ai_manual_text
from winrobo.gui.highlighter import PythonSyntaxHighlighter

_CODE_FENCE_RE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_and_validate_code(raw_text: str) -> tuple[str, bool, str]:
    match = _CODE_FENCE_RE.search(raw_text)
    code = (match.group(1).strip() if match else raw_text.strip()) + "\n"
    try:
        ast.parse(code)
        return (code, True, "")
    except SyntaxError as exc:
        return (code, False, f"SyntaxError at line {exc.lineno}: {exc.msg}")


class AIView(QWidget):
    """Helps users collaborate with external LLMs via manual copy/export and script validation."""

    script_ready = Signal(str, str)  # (name, code)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        info = QLabel(
            "外部 LLM（ChatGPT / Claude / Gemini / ローカル LLM / CLI エージェント等）に "
            "WinRobo 用スクリプトを作成させるための連携画面です。",
            self,
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        btn_row = QHBoxLayout()
        self.btn_copy_manual = QPushButton("AI 用マニュアルをコピー", self)
        self.btn_export_manual = QPushButton("マニュアルをファイル保存...", self)
        self.btn_copy_manual.clicked.connect(self.copy_ai_manual_to_clipboard)
        self.btn_export_manual.clicked.connect(self.export_ai_manual_dialog)
        btn_row.addWidget(self.btn_copy_manual)
        btn_row.addWidget(self.btn_export_manual)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)

        layout.addWidget(
            QLabel(
                "外部 AI が生成した Python コード（```python ... ``` 含む）を貼り付けて構文チェック・保存できます:",
                self,
            )
        )
        self.code_preview = QPlainTextEdit(self)
        self.code_preview.setFont(QFont("Consolas", 10))
        self.code_preview.setPlaceholderText("外部 AI が作成した WinRobo スクリプトをここに貼り付け...")
        self._highlighter = PythonSyntaxHighlighter(self.code_preview.document())
        layout.addWidget(self.code_preview, 1)

        self.validation_label = QLabel("貼り付けたコードは自動実行されません。", self)
        layout.addWidget(self.validation_label)

        save_row = QHBoxLayout()
        save_row.addWidget(QLabel("スクリプト名:", self))
        self.name_edit = QLineEdit("ExternalAIScript", self)
        save_row.addWidget(self.name_edit, 1)
        self.btn_validate = QPushButton("構文チェック", self)
        self.btn_validate.clicked.connect(self.validate_pasted_code)
        self.btn_apply = QPushButton("エディタへ反映・保存", self)
        self.btn_apply.clicked.connect(self._apply_to_editor)
        save_row.addWidget(self.btn_validate)
        save_row.addWidget(self.btn_apply)
        layout.addLayout(save_row)

    def copy_ai_manual_to_clipboard(self) -> None:
        QApplication.clipboard().setText(get_ai_manual_text())
        self.validation_label.setText("AI スクリプト実装マニュアルをクリップボードにコピーしました")

    def export_ai_manual_dialog(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "AI マニュアルを保存", "WINROBO_AI_MANUAL.md", "Markdown (*.md)"
        )
        if not path:
            return
        Path(path).write_text(get_ai_manual_text(), encoding="utf-8")
        self.validation_label.setText(f"マニュアルを保存しました: {path}")

    def validate_pasted_code(self) -> tuple[str, bool, str]:
        raw = self.code_preview.toPlainText().strip()
        if not raw:
            self.validation_label.setText("コードが空です。")
            return ("", False, "empty")
        code, ok, err = extract_and_validate_code(raw)
        if ok:
            self.code_preview.setPlainText(code)
            self.validation_label.setText("構文チェック OK — エディタへ反映・保存できます")
        else:
            self.validation_label.setText(f"警告: 構文エラー ({err})")
        return (code, ok, err)

    def _apply_to_editor(self) -> None:
        code, ok, _err = self.validate_pasted_code()
        if not code.strip() or not ok:
            return
        name = self.name_edit.text().strip() or "ExternalAIScript"
        self.script_ready.emit(name, code)
