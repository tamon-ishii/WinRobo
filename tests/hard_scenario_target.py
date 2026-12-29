"""Challenging Windows GUI target app: Native UIA + Canvas OCR dynamic OTP + Canvas Drag-and-Drop + Multi-Window."""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class CustomPaintedCanvas(QWidget):
    """A custom-drawn canvas with ZERO child widgets / ZERO UIA accessibility nodes."""

    def __init__(self, otp_code: str, on_canvas_event, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(560, 260)
        self.otp_code = otp_code
        self._on_canvas_event = on_canvas_event

        self.drag_rect = QRect(30, 30, 150, 56)
        self.drop_rect = QRect(350, 30, 170, 56)
        self.verify_rect = QRect(30, 150, 210, 64)
        self.export_rect = QRect(300, 150, 210, 64)

        self._dragging = False
        self.drag_completed = False
        self.verify_clicked = False
        self.export_clicked = False

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#1e1e2e"))
        p.setFont(QFont("Arial", 13, QFont.Weight.Bold))

        # Dynamic OTP painted on canvas (only readable via OCR)
        p.setPen(QPen(QColor("#f1c40f"), 2))
        p.drawText(QRect(30, 98, 500, 36), Qt.AlignmentFlag.AlignCenter, f"CODE: {self.otp_code}")

        # Draggable block
        p.fillRect(self.drag_rect, QColor("#9b59b6" if not self.drag_completed else "#2ecc71"))
        p.setPen(QPen(QColor("#ffffff"), 2))
        p.drawRect(self.drag_rect)
        p.drawText(self.drag_rect, Qt.AlignmentFlag.AlignCenter, "DRAG ME")

        # Drop zone
        p.fillRect(self.drop_rect, QColor("#2ecc71" if self.drag_completed else "#34495e"))
        p.setPen(QPen(QColor("#ffffff"), 2))
        p.drawRect(self.drop_rect)
        p.drawText(self.drop_rect, Qt.AlignmentFlag.AlignCenter, "DROP ZONE")

        # "VERIFY CANVAS" button (unlocked after drag)
        p.fillRect(self.verify_rect, QColor("#2ecc71" if self.verify_clicked else "#3498db"))
        p.drawRect(self.verify_rect)
        p.drawText(self.verify_rect, Qt.AlignmentFlag.AlignCenter, "VERIFY CANVAS")

        # "EXPORT REPORT" button
        p.fillRect(self.export_rect, QColor("#2ecc71" if self.export_clicked else "#e67e22"))
        p.drawRect(self.export_rect)
        p.drawText(self.export_rect, Qt.AlignmentFlag.AlignCenter, "EXPORT REPORT")
        p.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        if self.drag_rect.contains(pos):
            self._dragging = True
        elif self.verify_rect.contains(pos) and self.drag_completed:
            self.verify_clicked = True
            self.update()
            self._on_canvas_event("VERIFY CANVAS")
        elif self.export_rect.contains(pos):
            self.export_clicked = True
            self.update()
            self._on_canvas_event("EXPORT REPORT")

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        if self._dragging:
            self._dragging = False
            if self.drop_rect.contains(pos):
                self.drag_completed = True
                self.update()
                self._on_canvas_event("DRAG_OK")


class ConfirmationDialogWindow(QWidget):
    """Second top-level window spawned asynchronously after canvas verification."""

    def __init__(self, on_approved) -> None:
        super().__init__()
        self.setWindowTitle("WinRobo Confirm Portal")
        self.resize(420, 180)
        self.move(180, 180)
        self._on_approved = on_approved

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Enter dynamic OTP code and click APPROVE:", self))
        self.code_edit = QLineEdit(self)
        self.code_edit.setObjectName("ApprovalInput")
        self.code_edit.setAccessibleName("ApprovalInput")
        layout.addWidget(self.code_edit)

        self.btn_approve = QPushButton("APPROVE", self)
        self.btn_approve.clicked.connect(self._approve)
        layout.addWidget(self.btn_approve)

    def _approve(self) -> None:
        self._on_approved(self.code_edit.text())
        self.close()


class HardScenarioApp(QWidget):
    def __init__(self, report_path: Path) -> None:
        super().__init__()
        self.report_path = report_path
        self.expected_otp = f"OTP-{random.randint(1000, 9999)}"
        self.state = {
            "expected_otp": self.expected_otp,
            "native_input": "",
            "native_apply_clicked": False,
            "canvas_drag_completed": False,
            "canvas_verify_clicked": False,
            "canvas_export_clicked": False,
            "approval_code": "",
            "approved": False,
        }
        self._confirm_win: ConfirmationDialogWindow | None = None

        self.setWindowTitle("WinRobo HardTarget App")
        self.resize(600, 400)
        self.move(100, 100)

        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.name_input = QLineEdit(self)
        self.name_input.setAccessibleName("TaskTitleInput")
        self.btn_apply = QPushButton("APPLY NATIVE", self)
        self.btn_apply.clicked.connect(self._on_native_apply)
        row.addWidget(self.name_input, 1)
        row.addWidget(self.btn_apply)
        layout.addLayout(row)

        self.status_label = QLabel("Ready", self)
        layout.addWidget(self.status_label)

        self.canvas = CustomPaintedCanvas(self.expected_otp, self._on_canvas_event, self)
        layout.addWidget(self.canvas, 1)

    def _write_report(self) -> None:
        self.report_path.write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def _on_native_apply(self) -> None:
        self.state["native_input"] = self.name_input.text()
        self.state["native_apply_clicked"] = True
        self.status_label.setText(f"Native Applied: {self.state['native_input']}")
        self._write_report()

    def _on_canvas_event(self, label: str) -> None:
        if label == "DRAG_OK":
            self.state["canvas_drag_completed"] = True
            self.status_label.setText("Canvas Drag Completed")
            self._write_report()
        elif label == "VERIFY CANVAS":
            self.state["canvas_verify_clicked"] = True
            self.status_label.setText("Canvas Verified - Opening portal...")
            self._write_report()
            QTimer.singleShot(800, self._open_confirm_portal)
        elif label == "EXPORT REPORT":
            self.state["canvas_export_clicked"] = True
            self.status_label.setText("Report Exported")
            self._write_report()

    def _open_confirm_portal(self) -> None:
        self._confirm_win = ConfirmationDialogWindow(self._on_approved)
        self._confirm_win.show()
        self._confirm_win.raise_()
        self._confirm_win.activateWindow()

    def _on_approved(self, code: str) -> None:
        self.state["approval_code"] = code
        self.state["approved"] = True
        self.status_label.setText(f"Approved: {code}")
        self._write_report()


def main() -> int:
    report_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("hard_report.json")
    app = QApplication(sys.argv)
    win = HardScenarioApp(report_path)
    win.show()
    win.raise_()
    win.activateWindow()
    return int(app.exec())


if __name__ == "__main__":
    sys.exit(main())
