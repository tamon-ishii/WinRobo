"""Live Windows automation test: Open native Save As file dialog and save with a non-duplicate filename."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import winrobo as wr
from winrobo.core.runner import ScriptProcessRunner

TARGET_EDITOR_CODE = '''
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication, QFileDialog, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

class MiniEditor(QWidget):
    def __init__(self, initial_dir: str) -> None:
        super().__init__()
        self.initial_dir = initial_dir
        self.setWindowTitle("WinRobo SaveDialog Target")
        self.resize(480, 300)
        self.move(140, 140)
        layout = QVBoxLayout(self)
        self.editor = QPlainTextEdit(self)
        self.editor.setAccessibleName("DocumentEditor")
        layout.addWidget(self.editor, 1)
        self.btn_save = QPushButton("SAVE AS...", self)
        self.btn_save.clicked.connect(self._save_as)
        layout.addWidget(self.btn_save)

    def _save_as(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save As", str(Path(self.initial_dir) / "report.txt"), "Text Files (*.txt)"
        )
        if path:
            Path(path).write_text(self.editor.toPlainText(), encoding="utf-8")

app = QApplication(sys.argv)
w = MiniEditor(sys.argv[1])
w.show()
w.raise_()
w.activateWindow()
sys.exit(app.exec())
'''


def test_unique_path_avoids_collisions(tmp_path: Path) -> None:
    p0 = wr.unique_path(tmp_path, "report", ".txt")
    assert p0.name == "report.txt"
    p0.write_text("v0", encoding="utf-8")

    p1 = wr.unique_path(tmp_path, "report", ".txt")
    assert p1.name == "report_1.txt"
    p1.write_text("v1", encoding="utf-8")

    p2 = wr.unique_path(tmp_path, "report", ".txt")
    assert p2.name == "report_2.txt"


def test_live_save_file_dialog_with_non_duplicate_name(tmp_path: Path) -> None:
    out_dir = tmp_path / "exports"
    out_dir.mkdir()
    # Pre-populate colliding files
    (out_dir / "report.txt").write_text("existing-0", encoding="utf-8")
    (out_dir / "report_1.txt").write_text("existing-1", encoding="utf-8")

    target_py = tmp_path / "mini_editor.py"
    target_py.write_text(TARGET_EDITOR_CODE, encoding="utf-8")

    live_env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    proc = subprocess.Popen(
        [sys.executable, str(target_py), str(out_dir)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=live_env,
    )
    try:
        script = f'''
import winrobo as wr

win = wr.window("WinRobo SaveDialog Target", timeout=10.0)
win.focus()
win.paste("売上レポート 2026-12-29\\n合計: 123,456円", target="DocumentEditor", mode="native", clear=True)
win.click("SAVE AS...", mode="native")

dest = wr.unique_path({str(out_dir)!r}, "report", ".txt")
saved = win.save_file_dialog(dest, timeout=10.0)
print(f"SAVED_TO={{saved}}")
'''
        runner = ScriptProcessRunner()
        res = runner.run_code(script)
        assert res.success is True, f"Failed: {res.error}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"

        expected = out_dir / "report_2.txt"
        assert expected.is_file()
        content = expected.read_text(encoding="utf-8")
        assert "売上レポート 2026-12-29" in content
        assert "合計: 123,456円" in content
        # Existing files untouched
        assert (out_dir / "report.txt").read_text(encoding="utf-8") == "existing-0"
        assert (out_dir / "report_1.txt").read_text(encoding="utf-8") == "existing-1"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5.0)
        except Exception:
            proc.kill()
