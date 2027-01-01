"""Tests for WinRobo AI CLI commands (--ai-manual, --export-ai-manual, --check-script, --run-script --json, --run-code --json)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_cli_and_mcp_share_unicode_result(tmp_path: Path) -> None:
    from winrobo.mcp_server import _call_tool

    path = tmp_path / "sample.py"
    code = "print('日本語—')"
    path.write_text(code, encoding="utf-8")
    for tool, args, value in [
        ("run_code", {"code": code}, code),
        ("run_script", {"path": str(path)}, str(path)),
    ]:
        actual, failed = _call_tool(tool, args)
        assert not failed
        result = _run_cli("--" + tool.replace("_", "-"), value, "--json")
        assert result.returncode == 0
        expected = json.loads(result.stdout)
        assert expected["stdout"].strip() == "日本語—"
        assert actual.pop("duration_ms") >= 0
        assert expected.pop("duration_ms") >= 0
        assert actual == expected


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT_DIR / "main.py"), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=20,
    )


def test_cli_ai_manual_plain_and_json_and_export(tmp_path: Path) -> None:
    r1 = _run_cli("--ai-manual")
    assert r1.returncode == 0
    assert "WinRobo AI スクリプト実装マニュアル" in r1.stdout
    assert "wr.window(" in r1.stdout

    r2 = _run_cli("--ai-manual", "--json")
    assert r2.returncode == 0
    data = json.loads(r2.stdout)
    assert "manual" in data and "save_file_dialog" in data["manual"]

    out_md = tmp_path / "manual.md"
    r3 = _run_cli("--export-ai-manual", str(out_md), "--json")
    assert r3.returncode == 0
    assert out_md.is_file()
    assert "WinRobo AI スクリプト実装マニュアル" in out_md.read_text(encoding="utf-8")

    r_lic = _run_cli("--licenses")
    assert r_lic.returncode == 0
    assert "PySide6" in r_lic.stdout
    assert "pywinauto" in r_lic.stdout
    assert "onnxruntime" in r_lic.stdout


def test_cli_check_script_and_run_script_and_run_code_json(tmp_path: Path) -> None:
    good = tmp_path / "good.py"
    good.write_text("import winrobo as wr\nwr.sleep(0.01)\nprint('CLI_JSON_OK')\n", encoding="utf-8")
    bad = tmp_path / "bad.py"
    bad.write_text("def broken(:\n", encoding="utf-8")

    rc_good = _run_cli("--check-script", str(good), "--json")
    assert rc_good.returncode == 0
    assert json.loads(rc_good.stdout)["valid"] is True

    rc_bad = _run_cli("--check-script", str(bad), "--json")
    assert rc_bad.returncode == 1
    assert json.loads(rc_bad.stdout)["valid"] is False

    run_res = _run_cli("--run-script", str(good), "--json")
    assert run_res.returncode == 0
    payload = json.loads(run_res.stdout)
    assert payload["success"] is True
    assert "CLI_JSON_OK" in payload["stdout"]
    assert isinstance(payload["steps"], list)

    inline_res = _run_cli("--run-code", "import winrobo as wr; print('INLINE_OK', wr.__version__)", "--json")
    assert inline_res.returncode == 0
    inline_data = json.loads(inline_res.stdout)
    assert inline_data["success"] is True
    assert "INLINE_OK" in inline_data["stdout"]
