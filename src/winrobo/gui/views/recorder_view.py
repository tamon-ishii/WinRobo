"""Action recorder control view."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from winrobo.core.win32_hooks import Win32GlobalHotkeyListener
from winrobo.gui.icons import bind_button_icon
from winrobo.recorder.codegen import generate_winrobo_script
from winrobo.recorder.hook import ActionRecorder, RecordedEvent


class RecorderView(QWidget):
    script_ready = Signal(str, str)  # (name, code)
    event_recorded = Signal(int)
    stop_hotkey_triggered = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._recorder = ActionRecorder(
            excluded_titles={"WinRobo"},
            on_event=self._on_raw_event,
        )
        self._stop_hotkey: Win32GlobalHotkeyListener | None = None
        self.event_recorded.connect(self._update_count_label)
        self.stop_hotkey_triggered.connect(self._on_stop_hotkey)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("操作録画から WinRobo Python スクリプトを自動生成します。", self))

        ctrl = QHBoxLayout()
        self.btn_start = QPushButton("録画開始", self)
        self.btn_pause = QPushButton("一時停止", self)
        self.btn_stop = QPushButton("録画停止・コード生成", self)
        self.btn_pause.setEnabled(False)
        self.btn_stop.setEnabled(False)
        bind_button_icon(self.btn_start, "btn_record.svg")
        bind_button_icon(self.btn_pause, "btn_pause.svg")
        bind_button_icon(self.btn_stop, "btn_stop.svg")

        self.btn_start.clicked.connect(self.start_recording)
        self.btn_pause.clicked.connect(self.toggle_pause)
        self.btn_stop.clicked.connect(self.stop_recording)

        ctrl.addWidget(self.btn_start)
        ctrl.addWidget(self.btn_pause)
        ctrl.addWidget(self.btn_stop)
        self.chk_insert_sleeps = QCheckBox("1秒以上の待機を wr.sleep() として自動挿入", self)
        ctrl.addWidget(self.chk_insert_sleeps)
        ctrl.addStretch(1)
        layout.addLayout(ctrl)

        self.status_label = QLabel("待機中 (イベント数: 0) | 録画停止ホットキー: Ctrl+Alt+F9", self)
        layout.addWidget(self.status_label)

        self.preview_editor = QPlainTextEdit(self)
        self.preview_editor.setFont(QFont("Consolas", 10))
        self.preview_editor.setPlaceholderText("録画停止後に生成された Python コードが表示されます...")
        layout.addWidget(self.preview_editor, 1)

        save_row = QHBoxLayout()
        save_row.addWidget(QLabel("保存スクリプト名:", self))
        self.name_edit = QLineEdit("RecordedScript", self)
        save_row.addWidget(self.name_edit, 1)
        self.btn_send = QPushButton("スクリプトとして保存・エディタへ反映", self)
        bind_button_icon(self.btn_send, "btn_save.svg")
        self.btn_send.clicked.connect(self._send_to_editor)
        save_row.addWidget(self.btn_send)
        layout.addLayout(save_row)

    def set_excluded_hwnd(self, hwnd: int) -> None:
        if hwnd:
            self._recorder.excluded_hwnds.add(int(hwnd))

    def _on_raw_event(self, _ev: RecordedEvent) -> None:
        self.event_recorded.emit(len(self._recorder.events))

    def _update_count_label(self, count: int) -> None:
        state = "一時停止中" if self._recorder.is_paused else "録画中"
        self.status_label.setText(f"{state} (イベント数: {count})")

    def _on_stop_hotkey(self) -> None:
        if self._recorder.is_recording:
            self.stop_recording()

    def start_recording(self, *, attach_hooks: bool = True) -> None:
        self._recorder.start(attach_hooks=attach_hooks)
        if attach_hooks:
            try:
                self._stop_hotkey = Win32GlobalHotkeyListener(
                    "<ctrl>+<alt>+f9", self.stop_hotkey_triggered.emit
                )
                self._stop_hotkey.start()
            except Exception:
                self._stop_hotkey = None
        self.btn_start.setEnabled(False)
        self.btn_pause.setEnabled(True)
        self.btn_pause.setText("一時停止")
        self.btn_stop.setEnabled(True)
        self.status_label.setText("録画中 (イベント数: 0) | Ctrl+Alt+F9 で停止")

    def toggle_pause(self) -> None:
        if self._recorder.is_paused:
            self._recorder.resume()
            self.btn_pause.setText("一時停止")
        else:
            self._recorder.pause()
            self.btn_pause.setText("再開")
        self._update_count_label(len(self._recorder.events))

    def stop_recording(self) -> str:
        if self._stop_hotkey is not None:
            try:
                self._stop_hotkey.stop()
            except Exception:
                pass
            self._stop_hotkey = None
        events = self._recorder.stop()
        code = generate_winrobo_script(
            events,
            insert_sleeps=self.chk_insert_sleeps.isChecked(),
        )
        self.preview_editor.setPlainText(code)
        self.btn_start.setEnabled(True)
        self.btn_pause.setEnabled(False)
        self.btn_stop.setEnabled(False)
        self.status_label.setText(f"録画完了 (イベント数: {len(events)})")
        return code

    def _send_to_editor(self) -> None:
        code = self.preview_editor.toPlainText().strip()
        if not code:
            return
        name = self.name_edit.text().strip() or "RecordedScript"
        self.script_ready.emit(name, code + "\n")
