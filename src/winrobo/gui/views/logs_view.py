"""Real-time execution log and history view."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from winrobo.gui.icons import bind_button_icon
from winrobo.scheduler.store import RunHistoryRecord, WorkspaceStore


class LogsView(QWidget):
    def __init__(self, store: WorkspaceStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self._history_items: list[RunHistoryRecord] = []
        self._build_ui()
        self.refresh_history()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        top.addWidget(QLabel("リアルタイムログ", self))
        top.addStretch(1)
        self.btn_clear = QPushButton("ログクリア", self)
        bind_button_icon(self.btn_clear, "btn_clear.svg")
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
        bind_button_icon(self.btn_refresh, "btn_refresh.svg")
        self.btn_refresh.clicked.connect(self.refresh_history)
        hist_top.addWidget(self.btn_refresh)
        layout.addLayout(hist_top)

        self.history_table = QTableWidget(0, 5, self)
        self.history_table.setHorizontalHeaderLabels(
            ["開始時刻", "スクリプト", "トリガー", "結果", "詳細/エラー"]
        )
        self.history_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.history_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.history_table.currentCellChanged.connect(self._on_history_row_changed)
        layout.addWidget(self.history_table, 1)

        layout.addWidget(QLabel("選択履歴の詳細 (stdout / stderr / error)", self))
        self.history_detail = QPlainTextEdit(self)
        self.history_detail.setReadOnly(True)
        self.history_detail.setFont(QFont("Consolas", 9))
        self.history_detail.setMaximumHeight(110)
        self.history_detail.setPlaceholderText("上の実行履歴テーブルから行を選択すると stdout / stderr が表示されます")
        layout.addWidget(self.history_detail)

        dbg_top = QHBoxLayout()
        dbg_top.addWidget(QLabel("視覚認識デバッグキャプチャ (検出枠オーバーレイ PNG)", self))
        dbg_top.addStretch(1)
        self.btn_open_debug = QPushButton("選択画像を開く", self)
        bind_button_icon(self.btn_open_debug, "btn_import.svg")
        self.btn_open_debug.clicked.connect(self.open_selected_debug_capture)
        dbg_top.addWidget(self.btn_open_debug)
        layout.addLayout(dbg_top)

        self.debug_list = QListWidget(self)
        self.debug_list.setMaximumHeight(95)
        layout.addWidget(self.debug_list)

    def append_log(self, line: str) -> None:
        self.log_console.appendPlainText(line)

    def refresh_history(self) -> None:
        items = list(reversed(self.store.list_history(limit=100)))
        self._history_items = items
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
        self.refresh_debug_captures()

    def _on_history_row_changed(self, row: int, _col: int, _prev_row: int, _prev_col: int) -> None:
        if row < 0 or row >= len(self._history_items):
            self.history_detail.clear()
            return
        rec = self._history_items[row]
        parts = [
            f"Script: {rec.script_name} | Trigger: {rec.trigger_type} | Exit: {rec.exit_code}",
            f"Started: {rec.started_at} | Finished: {rec.finished_at}",
        ]
        if rec.error:
            parts.append(f"--- ERROR ---\n{rec.error}")
        if rec.stdout:
            parts.append(f"--- STDOUT ---\n{rec.stdout.rstrip()}")
        if rec.stderr:
            parts.append(f"--- STDERR ---\n{rec.stderr.rstrip()}")
        self.history_detail.setPlainText("\n".join(parts))

    def refresh_debug_captures(self) -> None:
        self.debug_list.clear()
        dbg_dir = self.store.data_dir / "debug_captures"
        if not dbg_dir.is_dir():
            return
        for img_path in sorted(dbg_dir.glob("*.png"), reverse=True)[:30]:
            item = QListWidgetItem(img_path.name)
            item.setData(Qt.ItemDataRole.UserRole, str(img_path))
            self.debug_list.addItem(item)

    def open_selected_debug_capture(self) -> None:
        item = self.debug_list.currentItem()
        if item is None:
            return
        path = Path(str(item.data(Qt.ItemDataRole.UserRole)))
        if path.is_file() and hasattr(os, "startfile"):
            os.startfile(str(path))  # type: ignore[attr-defined]
