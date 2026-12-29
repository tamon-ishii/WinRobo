"""Real-time execution log and history view."""

from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from winrobo.scheduler.store import WorkspaceStore


class LogsView(QWidget):
    def __init__(self, store: WorkspaceStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self._build_ui()
        self.refresh_history()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        top.addWidget(QLabel("リアルタイムログ", self))
        top.addStretch(1)
        self.btn_clear = QPushButton("ログクリア", self)
        self.btn_clear.clicked.connect(lambda: self.log_console.clear())
        top.addWidget(self.btn_clear)
        layout.addLayout(top)

        self.log_console = QPlainTextEdit(self)
        self.log_console.setReadOnly(True)
        self.log_console.setFont(QFont("Consolas", 9))
        layout.addWidget(self.log_console, 1)

        hist_top = QHBoxLayout()
        hist_top.addWidget(QLabel("実行履歴", self))
        hist_top.addStretch(1)
        self.btn_refresh = QPushButton("履歴更新", self)
        self.btn_refresh.clicked.connect(self.refresh_history)
        hist_top.addWidget(self.btn_refresh)
        layout.addLayout(hist_top)

        self.history_table = QTableWidget(0, 5, self)
        self.history_table.setHorizontalHeaderLabels(
            ["開始時刻", "スクリプト", "トリガー", "結果", "詳細/エラー"]
        )
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.history_table, 1)

    def append_log(self, line: str) -> None:
        self.log_console.appendPlainText(line)

    def refresh_history(self) -> None:
        items = list(reversed(self.store.list_history(limit=100)))
        self.history_table.setRowCount(len(items))
        for row, rec in enumerate(items):
            if rec.skipped:
                status = "スキップ"
            elif rec.cancelled:
                status = "中断"
            elif rec.success:
                status = "成功"
            else:
                status = f"失敗 ({rec.exit_code})"
            self.history_table.setItem(row, 0, QTableWidgetItem(rec.started_at[:19]))
            self.history_table.setItem(row, 1, QTableWidgetItem(rec.script_name))
            self.history_table.setItem(row, 2, QTableWidgetItem(rec.trigger_type))
            self.history_table.setItem(row, 3, QTableWidgetItem(status))
            self.history_table.setItem(row, 4, QTableWidgetItem(rec.error or ""))
