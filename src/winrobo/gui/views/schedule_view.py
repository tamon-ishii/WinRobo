"""Schedule & extensible trigger management view."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHeaderView, QTableWidgetItem, QWidget

from winrobo.gui.icons import bind_button_icon
from winrobo.gui.views.ui_schedule_view import Ui_ScheduleView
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
        self.ui = Ui_ScheduleView()
        self.ui.setupUi(self)

        self.name_edit = self.ui.name_edit
        self.script_combo = self.ui.script_combo
        self.trigger_type_combo = self.ui.trigger_type_combo
        self.kind_combo = self.ui.kind_combo
        self.spec_edit = self.ui.spec_edit
        self.interval_spin = self.ui.interval_spin
        self.policy_combo = self.ui.policy_combo
        self.timeout_spin = self.ui.timeout_spin
        self.btn_add = self.ui.btn_add
        self.table = self.ui.table
        self.btn_update = self.ui.btn_update
        self.btn_run_now = self.ui.btn_run_now
        self.btn_toggle = self.ui.btn_toggle
        self.btn_delete = self.ui.btn_delete
        self.btn_refresh = self.ui.btn_refresh
        self.status_label = self.ui.status_label

        for t in self.scheduler.registry.available_types():
            self.trigger_type_combo.addItem(t)
        self.trigger_type_combo.setCurrentText("time")
        self.trigger_type_combo.currentTextChanged.connect(self._on_trigger_type_changed)
        self.kind_combo.currentTextChanged.connect(self._on_kind_changed)
        self.interval_spin.setVisible(False)

        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.currentCellChanged.connect(self._on_row_selected)

        bind_button_icon(self.btn_add, "btn_new.svg")
        bind_button_icon(self.btn_update, "btn_save.svg")
        bind_button_icon(self.btn_run_now, "btn_play.svg")
        bind_button_icon(self.btn_toggle, "btn_toggle.svg")
        bind_button_icon(self.btn_delete, "btn_delete.svg")
        bind_button_icon(self.btn_refresh, "btn_refresh.svg")

        self.btn_add.clicked.connect(self.add_job)
        self.btn_update.clicked.connect(self.update_selected_job)
        self.btn_run_now.clicked.connect(self.run_selected_job_now)
        self.btn_toggle.clicked.connect(self.toggle_selected_job)
        self.btn_delete.clicked.connect(self.delete_selected_job)
        self.btn_refresh.clicked.connect(self.refresh)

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

    def _build_job_from_form(self, *, job_id: str | None = None, enabled: bool = True) -> JobRecord | None:
        script_id = self.script_combo.currentData()
        if not script_id:
            self.status_label.setText("スクリプトを選択してください")
            return None
        name = self.name_edit.text().strip() or f"Job-{uuid.uuid4().hex[:4]}"
        ttype = self.trigger_type_combo.currentText() or "time"
        if ttype == "time":
            kind = self.kind_combo.currentText()
            if kind == "interval":
                cfg = {"schedule_kind": "interval", "seconds": int(self.interval_spin.value())}
            elif kind == "date":
                run_at = self.spec_edit.text().strip()
                if not run_at:
                    self.status_label.setText("実行日時 (ISO形式) を入力してください")
                    return None
                cfg = {"schedule_kind": "date", "run_at": run_at}
            else:
                cron_str = self.spec_edit.text().strip() or "0 9 * * *"
                if len(cron_str.split()) != 5:
                    self.status_label.setText("cron 式は 5 フィールド (例: 0 9 * * *) で指定してください")
                    return None
                cfg = {"schedule_kind": "cron", "cron": cron_str}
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

        return JobRecord(
            id=job_id or uuid.uuid4().hex[:10],
            name=name,
            script_id=str(script_id),
            enabled=enabled,
            trigger_type=ttype,
            trigger_config=cfg,
            concurrency_policy=self.policy_combo.currentText(),
            timeout_seconds=float(self.timeout_spin.value()),
        )

    def _on_row_selected(self, row: int, _col: int, _prev_r: int, _prev_c: int) -> None:
        if row < 0:
            return
        item = self.table.item(row, 0)
        if item is None:
            return
        jid = item.data(Qt.ItemDataRole.UserRole)
        job = next((j for j in self.store.list_jobs() if j.id == jid), None)
        if job is None:
            return
        self.name_edit.setText(job.name)
        idx = self.script_combo.findData(job.script_id)
        if idx >= 0:
            self.script_combo.setCurrentIndex(idx)
        self.trigger_type_combo.setCurrentText(job.trigger_type)
        cfg = job.trigger_config
        if job.trigger_type == "time":
            kind = str(cfg.get("schedule_kind", "cron"))
            self.kind_combo.setCurrentText(kind)
            if kind == "interval":
                self.interval_spin.setValue(max(1, int(cfg.get("seconds", 60))))
            elif kind == "date":
                self.spec_edit.setText(str(cfg.get("run_at", "")))
            else:
                self.spec_edit.setText(str(cfg.get("cron", "0 9 * * *")))
        elif job.trigger_type == "window":
            self.spec_edit.setText(str(cfg.get("title", "")))
        elif job.trigger_type == "file":
            d = str(cfg.get("directory", ""))
            p = str(cfg.get("pattern", "*"))
            self.spec_edit.setText(f"{d}|{p}" if p and p != "*" else d)
        elif job.trigger_type == "hotkey":
            self.spec_edit.setText(str(cfg.get("hotkey", "")))
        self.policy_combo.setCurrentText(job.concurrency_policy)
        self.timeout_spin.setValue(int(job.timeout_seconds))

    def add_job(self) -> JobRecord | None:
        job = self._build_job_from_form()
        if job is None:
            return None
        self.store.save_job(job)
        self.scheduler.reload_jobs()
        self.refresh()
        self.status_label.setText(f"ジョブを追加しました: {job.name}")
        self.jobs_changed.emit()
        return job

    def update_selected_job(self) -> JobRecord | None:
        jid = self._selected_job_id()
        if not jid:
            self.status_label.setText("編集するジョブ行を選択してください")
            return None
        existing = next((j for j in self.store.list_jobs() if j.id == jid), None)
        if existing is None:
            return None
        updated = self._build_job_from_form(job_id=existing.id, enabled=existing.enabled)
        if updated is None:
            return None
        self.store.save_job(updated)
        self.scheduler.reload_jobs()
        self.refresh()
        self.status_label.setText(f"ジョブを更新しました: {updated.name}")
        self.jobs_changed.emit()
        return updated

    def run_selected_job_now(self) -> bool:
        jid = self._selected_job_id()
        if not jid:
            self.status_label.setText("テスト実行するジョブ行を選択してください")
            return False
        self.status_label.setText("テスト実行を開始しました...")
        threading.Thread(target=self.scheduler.run_job_now, args=(jid,), daemon=True).start()
        return True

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
