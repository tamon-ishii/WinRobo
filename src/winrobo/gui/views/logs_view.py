"""Real-time execution log and history view."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QListWidgetItem, QTableWidgetItem, QWidget

from winrobo.gui.icons import bind_button_icon
from winrobo.gui.views.ui_logs_view import Ui_LogsView
from winrobo.scheduler.store import RunHistoryRecord, WorkspaceStore


class LogsView(QWidget):
    def __init__(self, store: WorkspaceStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.store = store
        self._history_items: list[RunHistoryRecord] = []
        self._build_ui()
        self.refresh_history()

    def _build_ui(self) -> None:
        self.ui = Ui_LogsView()
        self.ui.setupUi(self)

        self.btn_clear = self.ui.btn_clear
        self.log_console = self.ui.log_console
        self.btn_refresh = self.ui.btn_refresh
        self.history_table = self.ui.history_table
        self.history_detail = self.ui.history_detail
        self.btn_open_debug = self.ui.btn_open_debug
        self.debug_list = self.ui.debug_list

        bind_button_icon(self.btn_clear, "btn_clear.svg")
        bind_button_icon(self.btn_refresh, "btn_refresh.svg")
        bind_button_icon(self.btn_open_debug, "btn_import.svg")

        self.btn_clear.clicked.connect(self.log_console.clear)
        self.btn_refresh.clicked.connect(self.refresh_history)
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.history_table.currentCellChanged.connect(self._on_history_row_changed)
        self.btn_open_debug.clicked.connect(self.open_selected_debug_capture)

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
