"""AI Python script generator view (never auto-executes generated code)."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from winrobo.ai.generator import AIScriptGenerator, GeneratedScriptResult
from winrobo.cli import get_ai_manual_text
from winrobo.config.settings import AppSettings
from winrobo.core.native_backend import PywinautoBackend


class AIGenerateWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        settings: AppSettings,
        instruction: str,
        include_windows: bool,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._instruction = instruction
        self._include_windows = include_windows

    def run(self) -> None:
        try:
            open_windows = None
            if self._include_windows:
                open_windows = [w["title"] for w in PywinautoBackend().list_windows()]
            gen = AIScriptGenerator(self._settings.llm)
            res = gen.generate(self._instruction, open_windows=open_windows)
            self.completed.emit(res)
        except Exception as exc:
            self.failed.emit(str(exc))


class AIView(QWidget):
    script_ready = Signal(str, str)  # (name, code)

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._worker: AIGenerateWorker | None = None
        self._build_ui()
        self.update_settings(settings)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        self.provider_label = QLabel("", self)
        top_row = QHBoxLayout()
        top_row.addWidget(self.provider_label, 1)
        self.btn_copy_manual = QPushButton("AI 用マニュアルをコピー", self)
        self.btn_copy_manual.clicked.connect(self.copy_ai_manual_to_clipboard)
        top_row.addWidget(self.btn_copy_manual)
        layout.addLayout(top_row)

        layout.addWidget(QLabel("自動化したい操作を自然言語で指示してください:", self))
        self.prompt_input = QPlainTextEdit(self)
        self.prompt_input.setMaximumHeight(110)
        self.prompt_input.setPlaceholderText("例: メモ帳を開いて「テスト」と入力し、Ctrl+S で保存ダイアログを開く")
        layout.addWidget(self.prompt_input)

        opt_row = QHBoxLayout()
        self.chk_windows = QCheckBox("現在開いているウィンドウ一覧をコンテキストに添付", self)
        self.chk_windows.setChecked(True)
        opt_row.addWidget(self.chk_windows)
        opt_row.addStretch(1)
        self.btn_generate = QPushButton("AI でコード生成", self)
        self.btn_generate.clicked.connect(self.start_generation)
        opt_row.addWidget(self.btn_generate)
        layout.addLayout(opt_row)

        self.validation_label = QLabel("生成コードは自動実行されません。必ず内容を確認してください。", self)
        layout.addWidget(self.validation_label)

        self.code_preview = QPlainTextEdit(self)
        self.code_preview.setFont(QFont("Consolas", 10))
        layout.addWidget(self.code_preview, 1)

        save_row = QHBoxLayout()
        save_row.addWidget(QLabel("スクリプト名:", self))
        self.name_edit = QLineEdit("AIGeneratedScript", self)
        save_row.addWidget(self.name_edit, 1)
        self.btn_apply = QPushButton("エディタへ反映・保存", self)
        self.btn_apply.clicked.connect(self._apply_to_editor)
        save_row.addWidget(self.btn_apply)
        layout.addLayout(save_row)

    def update_settings(self, settings: AppSettings) -> None:
        self._settings = settings
        self.provider_label.setText(
            f"現在のプロバイダ: {settings.llm.provider} / モデル: {settings.llm.model}"
        )

    def start_generation(self) -> None:
        instruction = self.prompt_input.toPlainText().strip()
        if not instruction:
            return
        self.btn_generate.setEnabled(False)
        self.validation_label.setText("生成中...")
        self._worker = AIGenerateWorker(
            self._settings, instruction, self.chk_windows.isChecked(), self
        )
        self._worker.completed.connect(self._on_completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_completed(self, result: GeneratedScriptResult) -> None:
        self.btn_generate.setEnabled(True)
        self.code_preview.setPlainText(result.code)
        if result.is_valid:
            self.validation_label.setText(
                f"構文チェック OK ({result.provider}/{result.model}) — 内容確認後に保存・実行してください"
            )
        else:
            self.validation_label.setText(f"警告: 構文エラーを検出 ({result.syntax_error})")

    def _on_failed(self, err: str) -> None:
        self.btn_generate.setEnabled(True)
        self.validation_label.setText(f"エラー: {err}")

    def copy_ai_manual_to_clipboard(self) -> None:
        QApplication.clipboard().setText(get_ai_manual_text())
        self.validation_label.setText("AI スクリプト実装マニュアルをクリップボードにコピーしました")

    def _apply_to_editor(self) -> None:
        code = self.code_preview.toPlainText().strip()
        if not code:
            return
        name = self.name_edit.text().strip() or "AIGeneratedScript"
        self.script_ready.emit(name, code + "\n")
