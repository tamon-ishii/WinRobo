"""End-to-end live Windows automation test for the upgraded hard hybrid scenario."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

from winrobo.scheduler.engine import SchedulerEngine
from winrobo.scheduler.store import JobRecord, WorkspaceStore


HARD_SCENARIO_SCRIPT = '''"""Hard hybrid scenario: Native UIA + Clipboard Paste + Canvas OCR Dynamic OTP + Canvas Drag-and-Drop + Multi-Window."""

import winrobo as wr

# 1. Attach to target window (Native UIA)
win = wr.window("WinRobo HardTarget App", timeout=10.0)
win.focus()

# 2. Fast Japanese clipboard paste into native input + native button click
win.paste("自動処理テスト-01", target="TaskTitleInput", mode="native", clear=True)
win.click("APPLY NATIVE", mode="native")

# 3. Read dynamic random OTP painted ONLY on the non-UIA Canvas via local ONNX OCR
otp = win.read_text(r"OTP-\\d{4}", timeout=10.0)
print(f"EXTRACTED_OTP={otp}")

# 4. Perform Canvas Drag-and-Drop ("DRAG ME" -> "DROP ZONE") via local ONNX Vision
win.drag("DRAG ME", "DROP ZONE", mode="auto", timeout=10.0, duration=0.25)
wr.sleep(0.2)

# 5. Click unlocked Canvas-painted button ("VERIFY CANVAS") via local ONNX Vision fallback
res_canvas = win.click("VERIFY CANVAS", mode="auto", timeout=10.0)
assert res_canvas is not None and res_canvas.backend == "vision", f"Expected vision fallback, got {res_canvas}"

# 6. Wait for delayed 2nd window, enter the dynamically extracted OTP, and click APPROVE
portal = wr.window("WinRobo Confirm Portal", timeout=10.0)
portal.focus()
portal.type_text(otp, target="ApprovalInput", mode="native", clear=True)
portal.click("APPROVE", mode="native")

# 7. Switch back to main window and click 2nd Canvas-painted button via ONNX Vision
win.focus()
wr.sleep(0.3)
res_export = win.click("EXPORT REPORT", mode="auto", timeout=10.0)
assert res_export is not None and res_export.backend == "vision", f"Expected vision fallback, got {res_export}"

print("HARD_SCENARIO_COMPLETE")
'''


def test_hard_live_hybrid_scenario_via_scheduler(tmp_path: Path) -> None:
    report_path = tmp_path / "hard_report.json"
    target_script = Path(__file__).resolve().parent / "hard_scenario_target.py"

    live_env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    target_proc = subprocess.Popen(
        [sys.executable, str(target_script), str(report_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=live_env,
    )
    try:
        store = WorkspaceStore(tmp_path / "workspace")
        script_rec = store.save_script("HardHybridScenario", HARD_SCENARIO_SCRIPT)
        store.save_job(
            JobRecord(
                id="hard_job",
                name="HardScenarioTrigger",
                script_id=script_rec.id,
                enabled=True,
                trigger_type="time",
                trigger_config={"schedule_kind": "interval", "seconds": 1.0},
                concurrency_policy="skip",
            )
        )

        finished_ev = threading.Event()
        completed_records = []
        logs: list[str] = []

        def on_history(rec) -> None:
            if not rec.skipped:
                completed_records.append(rec)
                finished_ev.set()

        engine = SchedulerEngine(store, on_log=logs.append, on_history=on_history)
        engine.start()
        try:
            assert finished_ev.wait(timeout=40.0), "Scenario timed out. Logs:\n" + "\n".join(logs)
        finally:
            engine.stop()

        assert len(completed_records) >= 1
        first = completed_records[0]
        assert first.success is True, (
            f"Hard scenario failed: {first.error}\nSTDOUT:\n{first.stdout}\nSTDERR:\n{first.stderr}\nLOGS:\n"
            + "\n".join(logs)
        )
        assert "HARD_SCENARIO_COMPLETE" in first.stdout

        assert report_path.is_file(), "Target app did not write report JSON"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        assert report["native_apply_clicked"] is True
        assert report["native_input"] == "自動処理テスト-01"
        assert report["canvas_drag_completed"] is True
        assert report["canvas_verify_clicked"] is True
        assert report["approved"] is True
        assert report["approval_code"] == report["expected_otp"]
        assert report["canvas_export_clicked"] is True
    finally:
        target_proc.terminate()
        try:
            target_proc.wait(timeout=5.0)
        except Exception:
            target_proc.kill()
