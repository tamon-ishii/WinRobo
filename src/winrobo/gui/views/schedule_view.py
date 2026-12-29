"""Schedule & extensible trigger management view."""

from __future__ import annotations

import uuid
from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from winrobo.scheduler.engine import SchedulerEngine
from winrobo.scheduler.store import JobRecord, WorkspaceStore


class ScheduleView(QWidget):
    jobs_changed = Signal()

    def __init__(
        self,
        store: WorkspaceStore,
        scheduler: SchedulerEngine,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.scheduler = scheduler
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Add form
        form = QHBoxLayout()
        self.name_edit = QLineEdit(self)
        self.name_edit.setPlaceholderText("ジョブ名")
        form.addWidget(self.name_edit)

        self.script_combo = QComboBox(self)
        form.addWidget(self.script_combo)

        self.trigger_type_combo = QComboBox(self)
        for t in self.scheduler.registry.available_types():
            self.trigger_type_combo.addItem(t)
        self.trigger_type_combo.setCurrentText("time")
        self.trigger_type_combo.currentTextChanged.connect(self._on_trigger_type_changed)
        form.addWidget(self.trigger_type_combo)

        self.kind_combo = QComboBox(self)
        self.kind_combo.addItems(["cron", "interval", "date"])
        self.kind_combo.currentTextChanged.connect(self._on_kind_changed)
        form.addWidget(self.kind_combo)

        self.spec_edit = QLineEdit("0 9 * * *", self)
        self.spec_edit.setPlaceholderText("cron: '0 9 * * *' / date: ISO日時")
        form.addWidget(self.spec_edit, 1)

        self.interval_spin = QSpinBox(self)
        self.interval_spin.setRange(1, 86400)
        self.interval_spin.setValue(60)
        self.interval_spin.setSuffix(" 秒")
        self.interval_spin.setVisible(False)
        form.addWidget(self.interval_spin)

        self.policy_combo = QComboBox(self)
        self.policy_combo.addItems(["queue", "skip"])
        form.addWidget(self.policy_combo)

        self.btn_add = QPushButton("追加", self)
        self.btn_add.clicked.connect(self.add_job)
        form.addWidget(self.btn_add)
        layout.addLayout(form)

        # Jobs table
        self.table = QTableWidget(0, 6, self)
        self.table.setHorizontalHeaderLabels(
            ["ジョブ名", "スクリプト", "トリガー", "ポリシー", "状態", "次回実行時刻"]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(self.table, 1)

        btns = QHBoxLayout()
        self.btn_toggle = QPushButton("有効/無効 切替", self)
        self.btn_delete = QPushButton("削除", self)
        self.btn_refresh = QPushButton("更新", self)
        self.btn_toggle.clicked.connect(self.toggle_selected_job)
        self.btn_delete.clicked.connect(self.delete_selected_job)
        self.btn_refresh.clicked.connect(self.refresh)
        btns.addWidget(self.btn_toggle)
        btns.addWidget(self.btn_delete)
        btns.addWidget(self.btn_refresh)
        btns.addStretch(1)
        layout.addLayout(btns)

    def _on_trigger_type_changed(self, ttype: str) -> None:
        is_time = ttype == "time"
        self.kind_combo.setVisible(is_time)
        if is_time:
            self._on_kind_changed(self.kind_combo.currentText())
        else:
            self.interval_spin.setVisible(False)
            self.spec_edit.setVisible(True)
            if ttype == "window":
                self.spec_edit.setText("")
                self.spec_edit.setPlaceholderText("対象ウィンドウタイトル (部分一致)")
            elif ttype == "file":
                self.spec_edit.setText("")
                self.spec_edit.setPlaceholderText("監視フォルダパス (例: C:/inbox|*.csv)")
            elif ttype == "hotkey":
                self.spec_edit.setText("<ctrl>+<alt>+1")
                self.spec_edit.setPlaceholderText("例: <ctrl>+<alt>+1")

    def _on_kind_changed(self, kind: str) -> None:
        is_interval = kind == "interval"
        self.interval_spin.setVisible(is_interval)
        self.spec_edit.setVisible(not is_interval)
        if kind == "cron":
            self.spec_edit.setPlaceholderText("例: 0 9 * * * (毎日 09:00)")
        elif kind == "date":
            self.spec_edit.setPlaceholderText("例: 2026-12-30T09:00:00")

    def refresh(self) -> None:
        scripts = self.store.list_scripts()
        script_map = {s.id: s.name for s in scripts}
        self.script_combo.clear()
        for s in scripts:
            self.script_combo.addItem(s.name, s.id)

        jobs = self.store.list_jobs()
        self.table.setRowCount(len(jobs))
        for row, job in enumerate(jobs):
            nrt = self.scheduler.next_run_time(job.id)
            nrt_str = nrt.strftime("%Y-%m-%d %H:%M:%S") if isinstance(nrt, datetime) else "-"
            trig = self.scheduler.get_trigger(job.id)
            desc = trig.describe() if trig is not None else f"{job.trigger_type}: {job.trigger_config}"

            name_item = QTableWidgetItem(job.name)
            name_item.setData(Qt.ItemDataRole.UserRole, job.id)
            self.table.setItem(row, 0, name_item)
            self.table.setItem(row, 1, QTableWidgetItem(script_map.get(job.script_id, job.script_id)))
            self.table.setItem(row, 2, QTableWidgetItem(desc))
            self.table.setItem(row, 3, QTableWidgetItem(job.concurrency_policy))
            self.table.setItem(row, 4, QTableWidgetItem("有効" if job.enabled else "無効"))
            self.table.setItem(row, 5, QTableWidgetItem(nrt_str))

    def add_job(self) -> JobRecord | None:
        script_id = self.script_combo.currentData()
        if not script_id:
            return None
        name = self.name_edit.text().strip() or f"Job-{uuid.uuid4().hex[:4]}"
        ttype = self.trigger_type_combo.currentText() or "time"
        if ttype == "time":
            kind = self.kind_combo.currentText()
            if kind == "interval":
                cfg = {"schedule_kind": "interval", "seconds": int(self.interval_spin.value())}
            elif kind == "date":
                cfg = {"schedule_kind": "date", "run_at": self.spec_edit.text().strip()}
            else:
                cfg = {"schedule_kind": "cron", "cron": self.spec_edit.text().strip() or "0 9 * * *"}
        elif ttype == "window":
            cfg = {"title": self.spec_edit.text().strip()}
        elif ttype == "file":
            raw = self.spec_edit.text().strip()
            if "|" in raw:
                directory, pattern = raw.split("|", 1)
            else:
                directory, pattern = raw, "*"
            cfg = {"directory": directory.strip(), "pattern": pattern.strip() or "*"}
        elif ttype == "hotkey":
            cfg = {"hotkey": self.spec_edit.text().strip() or "<ctrl>+<alt>+1"}
        else:
            cfg = {"spec": self.spec_edit.text().strip()}

        job = JobRecord(
            id=uuid.uuid4().hex[:10],
            name=name,
            script_id=str(script_id),
            enabled=True,
            trigger_type=ttype,
            trigger_config=cfg,
            concurrency_policy=self.policy_combo.currentText(),
        )
        self.store.save_job(job)
        self.scheduler.reload_jobs()
        self.refresh()
        self.jobs_changed.emit()
        return job

    def _selected_job_id(self) -> str | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def toggle_selected_job(self) -> None:
        jid = self._selected_job_id()
        if not jid:
            return
        for job in self.store.list_jobs():
            if job.id == jid:
                job.enabled = not job.enabled
                self.store.save_job(job)
                break
        self.scheduler.reload_jobs()
        self.refresh()
        self.jobs_changed.emit()

    def delete_selected_job(self) -> None:
        jid = self._selected_job_id()
        if not jid:
            return
        self.store.delete_job(jid)
        self.scheduler.reload_jobs()
        self.refresh()
        self.jobs_changed.emit()
