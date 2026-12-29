"""End-to-end verification using the extracted Nuitka-compiled WinRobo.exe from dist Zip."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
DIST_ZIP = ROOT_DIR / "dist" / "WinRobo-0.1.0-win64.zip"


@pytest.mark.skipif(not DIST_ZIP.is_file(), reason="Distributable Zip not built yet")
def test_extracted_nuitka_exe_runs_hard_hybrid_and_save_dialog_scenarios(tmp_path: Path) -> None:
    extract_dir = tmp_path / "extracted"
    with zipfile.ZipFile(DIST_ZIP) as zf:
        zf.extractall(extract_dir)

    exe_path = extract_dir / "WinRobo-0.1.0-win64" / "WinRobo.exe"
    assert exe_path.is_file(), f"Missing WinRobo.exe in {extract_dir}"

    # 0. Verify AI manual & JSON CLI work directly from the compiled WinRobo.exe
    manual_res = subprocess.run(
        [str(exe_path), "--ai-manual", "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert manual_res.returncode == 0, f"--ai-manual failed: {manual_res.stderr}"
    manual_data = json.loads(manual_res.stdout)
    assert "WinRobo AI スクリプト実装マニュアル" in manual_data["manual"]

    # 1. Run hard hybrid scenario (Native UIA + ONNX OCR dynamic OTP + Canvas Drag-and-Drop + Multi-Window)
    #    directly through the compiled WinRobo.exe --run-script (exec() inside Nuitka EXE!)
    report_path = tmp_path / "exe_hard_report.json"
    target_script = Path(__file__).resolve().parent / "hard_scenario_target.py"
    live_env = {k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}
    target_proc = subprocess.Popen(
        [sys.executable, str(target_script), str(report_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=live_env,
    )
    try:
        from tests.test_hard_scenario import HARD_SCENARIO_SCRIPT

        scenario_file = tmp_path / "run_hard.py"
        scenario_file.write_text(HARD_SCENARIO_SCRIPT, encoding="utf-8")

        res = subprocess.run(
            [str(exe_path), "--run-script", str(scenario_file)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=45,
        )
        assert res.returncode == 0, (
            f"WinRobo.exe hard scenario failed (rc={res.returncode}):\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
        assert report_path.is_file()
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
