"""AI-friendly CLI commands for WinRobo (manual export, script check, exec, screen inspection)."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from typing import Any

from winrobo.core.runner import execute_script_file_cli, execute_script_in_process

_MANUAL_PATH = Path(__file__).resolve().parent / "assets" / "AI_SCRIPTING_MANUAL.md"
_LICENSES_PATH = Path(__file__).resolve().parent / "assets" / "THIRD_PARTY_LICENSES.txt"


def get_ai_manual_text() -> str:
    """Return the bundled WinRobo AI Scripting Manual markdown text."""
    if _MANUAL_PATH.is_file():
        return _MANUAL_PATH.read_text(encoding="utf-8")
    from winrobo.ai.prompt_builder import WINROBO_SYSTEM_PROMPT

    return WINROBO_SYSTEM_PROMPT


def get_third_party_licenses_text() -> str:
    """Return the bundled third-party OSS license notices text."""
    if _LICENSES_PATH.is_file():
        return _LICENSES_PATH.read_text(encoding="utf-8")
    root_lic = Path(__file__).resolve().parent.parent.parent / "THIRD_PARTY_LICENSES.txt"
    if root_lic.is_file():
        return root_lic.read_text(encoding="utf-8")
    return "Third-party license notices not found."


def _emit_output(payload: dict[str, Any], *, as_json: bool, plain_text: str = "") -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2), flush=True)
    elif plain_text:
        print(plain_text, flush=True)


def run_cli_action(args: Any) -> int | None:
    """Dispatch CLI-only flags. Returns an exit code if handled, or None to launch GUI."""
    as_json = bool(getattr(args, "json", False))

    if getattr(args, "ai_manual", False):
        text = get_ai_manual_text()
        _emit_output({"manual": text}, as_json=as_json, plain_text=text)
        return 0

    if getattr(args, "licenses", False):
        text = get_third_party_licenses_text()
        _emit_output({"licenses": text}, as_json=as_json, plain_text=text)
        return 0

    export_path = getattr(args, "export_ai_manual", None)
    if export_path is not None:
        dest = Path(export_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(get_ai_manual_text(), encoding="utf-8")
        _emit_output(
            {"ok": True, "path": str(dest.resolve())},
            as_json=as_json,
            plain_text=f"Exported AI manual to: {dest.resolve()}",
        )
        return 0

    check_path = getattr(args, "check_script", None)
    if check_path is not None:
        p = Path(check_path)
        if not p.is_file():
            _emit_output(
                {"valid": False, "error": f"File not found: {p}"},
                as_json=as_json,
                plain_text=f"ERROR: File not found: {p}",
            )
            return 2
        code = p.read_text(encoding="utf-8")
        try:
            ast.parse(code, filename=str(p))
            _emit_output(
                {"valid": True, "path": str(p.resolve()), "error": ""},
                as_json=as_json,
                plain_text=f"OK: {p} syntax is valid.",
            )
            return 0
        except SyntaxError as exc:
            err = f"SyntaxError at line {exc.lineno}: {exc.msg}"
            _emit_output(
                {"valid": False, "path": str(p.resolve()), "error": err},
                as_json=as_json,
                plain_text=f"INVALID: {err}",
            )
            return 1

    if getattr(args, "list_windows", False):
        from winrobo.core.native_backend import PywinautoBackend

        windows = PywinautoBackend().list_windows()
        plain = "\n".join(f"[{w['hwnd']}] {w['title']}" for w in windows)
        _emit_output({"windows": windows, "count": len(windows)}, as_json=as_json, plain_text=plain)
        return 0

    if getattr(args, "inspect_screen", False):
        from winrobo.core.native_backend import PywinautoBackend
        from winrobo.vision.pipeline import OmniParserOnnxPipeline
        from winrobo.vision.screen_capture import capture_screen, capture_window

        win_title = getattr(args, "window", None)
        if win_title:
            ref = PywinautoBackend().find_window(win_title, timeout=3.0)
            shot = capture_window(ref.hwnd)
        else:
            shot = capture_screen()
        elems = OmniParserOnnxPipeline().parse(shot.image, offset=shot.offset)
        serialized = [
            {
                "label": e.label,
                "source": e.source,
                "bbox": list(e.bbox),
                "center": list(e.center),
                "confidence": round(e.confidence, 4),
            }
            for e in elems
        ]
        plain = "\n".join(
            f"{e['source']}: {e['label']} @ {e['center']} ({e['confidence']})" for e in serialized
        )
        _emit_output(
            {"elements": serialized, "count": len(serialized)},
            as_json=as_json,
            plain_text=plain,
        )
        return 0

    run_code = getattr(args, "run_code", None)
    if run_code is not None:
        res = execute_script_in_process(str(run_code), script_name="<cli_inline>")
        payload = {
            "success": res.success,
            "cancelled": res.cancelled,
            "exit_code": res.exit_code,
            "duration_ms": res.duration_ms,
            "error": res.error,
            "stdout": res.stdout,
            "stderr": res.stderr,
            "steps": [s.to_dict() for s in res.steps],
        }
        if as_json:
            print(json.dumps(payload, ensure_ascii=False, indent=2), flush=True)
        else:
            if res.stdout:
                sys.stdout.write(res.stdout)
                sys.stdout.flush()
            if res.stderr:
                sys.stderr.write(res.stderr)
                sys.stderr.flush()
        return res.exit_code

    run_script = getattr(args, "run_script", None)
    if run_script is not None:
        if as_json:
            p = Path(run_script)
            if not p.is_file():
                _emit_output(
                    {"success": False, "exit_code": 2, "error": f"Script file not found: {p}"},
                    as_json=True,
                )
                return 2
            code = p.read_text(encoding="utf-8")
            res = execute_script_in_process(code, script_name=str(p))
            payload = {
                "success": res.success,
                "cancelled": res.cancelled,
                "exit_code": res.exit_code,
                "duration_ms": res.duration_ms,
                "error": res.error,
                "stdout": res.stdout,
                "stderr": res.stderr,
                "steps": [s.to_dict() for s in res.steps],
            }
            print(json.dumps(payload, ensure_ascii=False, indent=2), flush=True)
            return res.exit_code
        return execute_script_file_cli(Path(run_script))

    return None
