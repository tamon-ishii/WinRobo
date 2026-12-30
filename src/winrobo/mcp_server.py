"""Zero-dependency local stdio MCP (Model Context Protocol) server for WinRobo."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from typing import Any, TextIO

from winrobo import __version__
from winrobo.cli import get_ai_manual_text
from winrobo.config.settings import SettingsManager
from winrobo.core.runner import execute_script_in_process

PROTOCOL_VERSION = "2024-11-05"

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_ai_manual",
        "description": "Return the bundled WinRobo AI scripting manual (API reference and examples).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "list_windows",
        "description": "List currently visible Windows application titles and HWNDs.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "inspect_ui",
        "description": "Inspect native Windows UIA elements (UIMap / buttons / inputs) in a target window.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "window": {"type": "string", "description": "Target window title substring."},
                "control_type": {
                    "type": "string",
                    "description": "Optional UIA control_type filter (e.g. Button, Edit, MenuItem).",
                },
            },
            "required": ["window"],
        },
    },
    {
        "name": "inspect_screen",
        "description": "Parse visible UI elements using local ONNX OCR/OmniParser (optionally merged with UIA).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "window": {"type": "string", "description": "Optional target window title substring."},
                "include_ui": {
                    "type": "boolean",
                    "description": "If true and window is set, also include native UIA elements.",
                },
                "control_type": {"type": "string", "description": "Optional UIA control_type filter."},
            },
        },
    },
    {
        "name": "check_script",
        "description": "Syntax-check a WinRobo Python script (inline code or file path) without executing it.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Inline Python source code."},
                "path": {"type": "string", "description": "Path to a .py script file."},
            },
        },
    },
    {
        "name": "run_code",
        "description": "Execute inline WinRobo Python automation code and return stdout/stderr/steps.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python code using winrobo as wr."},
            },
            "required": ["code"],
        },
    },
    {
        "name": "run_script",
        "description": "Execute a WinRobo Python script file and return stdout/stderr/steps.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to a .py script file."},
            },
            "required": ["path"],
        },
    },
]


def _call_tool(name: str, arguments: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Execute a named MCP tool and return (payload, is_error)."""
    try:
        if name == "get_ai_manual":
            return ({"manual": get_ai_manual_text()}, False)

        if name == "list_windows":
            from winrobo.core.native_backend import PywinautoBackend

            windows = PywinautoBackend().list_windows()
            return ({"windows": windows, "count": len(windows)}, False)

        if name == "inspect_ui":
            from winrobo.core.native_backend import PywinautoBackend

            win_title = str(arguments.get("window") or "").strip()
            if not win_title:
                return ({"error": "window argument is required"}, True)
            control_type = arguments.get("control_type")
            backend = PywinautoBackend()
            ref = backend.find_window(win_title, timeout=3.0)
            elems = [e.to_dict() for e in backend.list_elements(ref, control_type=control_type)]
            return (
                {
                    "window": {"hwnd": ref.hwnd, "title": ref.title},
                    "control_type": control_type,
                    "elements": elems,
                    "count": len(elems),
                },
                False,
            )

        if name == "inspect_screen":
            from winrobo.core.native_backend import PywinautoBackend
            from winrobo.vision.model_manager import OnnxModelManager
            from winrobo.vision.pipeline import OmniParserOnnxPipeline
            from winrobo.vision.screen_capture import capture_screen, capture_window

            app_settings = SettingsManager().load()
            pipeline = OmniParserOnnxPipeline(
                model_manager=OnnxModelManager(
                    vision_settings=app_settings.vision,
                    offline_mode=app_settings.offline_mode,
                ),
                vision_settings=app_settings.vision,
            )
            win_title = arguments.get("window")
            include_ui = bool(arguments.get("include_ui", False))
            backend = PywinautoBackend()
            ref = None
            if win_title:
                ref = backend.find_window(str(win_title), timeout=3.0)
                shot = capture_window(ref.hwnd)
            else:
                shot = capture_screen()
            elems = pipeline.parse(shot.image, offset=shot.offset)
            serialized: list[dict[str, Any]] = [
                {
                    "label": e.label,
                    "source": e.source,
                    "bbox": list(e.bbox),
                    "center": list(e.center),
                    "confidence": round(e.confidence, 4),
                }
                for e in elems
            ]
            if include_ui and ref is not None:
                ui_elems = [
                    e.to_dict()
                    for e in backend.list_elements(ref, control_type=arguments.get("control_type"))
                ]
                serialized = ui_elems + serialized
            return ({"elements": serialized, "count": len(serialized)}, False)

        if name == "check_script":
            code = arguments.get("code")
            path = arguments.get("path")
            filename = "<inline>"
            if code is None:
                if not path:
                    return ({"valid": False, "error": "Provide either 'code' or 'path'"}, True)
                p = Path(str(path))
                if not p.is_file():
                    return ({"valid": False, "error": f"File not found: {p}"}, True)
                code = p.read_text(encoding="utf-8")
                filename = str(p)
            try:
                ast.parse(str(code), filename=filename)
                return ({"valid": True, "error": ""}, False)
            except SyntaxError as exc:
                return (
                    {"valid": False, "error": f"SyntaxError at line {exc.lineno}: {exc.msg}"},
                    False,
                )

        if name == "run_code":
            code = str(arguments.get("code") or "")
            res = execute_script_in_process(code, script_name="<mcp_inline>")
            return (
                {
                    "success": res.success,
                    "cancelled": res.cancelled,
                    "exit_code": res.exit_code,
                    "duration_ms": res.duration_ms,
                    "error": res.error,
                    "stdout": res.stdout,
                    "stderr": res.stderr,
                    "steps": [s.to_dict() for s in res.steps],
                },
                not res.success,
            )

        if name == "run_script":
            path = arguments.get("path")
            if not path:
                return ({"success": False, "error": "path argument is required"}, True)
            p = Path(str(path))
            if not p.is_file():
                return ({"success": False, "error": f"Script file not found: {p}"}, True)
            code = p.read_text(encoding="utf-8")
            res = execute_script_in_process(code, script_name=str(p))
            return (
                {
                    "success": res.success,
                    "cancelled": res.cancelled,
                    "exit_code": res.exit_code,
                    "duration_ms": res.duration_ms,
                    "error": res.error,
                    "stdout": res.stdout,
                    "stderr": res.stderr,
                    "steps": [s.to_dict() for s in res.steps],
                },
                not res.success,
            )

        return ({"error": f"Unknown tool: {name}"}, True)
    except Exception as exc:
        return ({"error": f"{type(exc).__name__}: {exc}"}, True)


def handle_mcp_request(req: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 MCP message and return a response dict (or None for notifications)."""
    req_id = req.get("id")
    method = str(req.get("method") or "")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "winrobo", "version": __version__},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}

    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            arguments = {}
        payload, is_error = _call_tool(tool_name, arguments)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [
                    {"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}
                ],
                "isError": is_error,
            },
        }

    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_mcp_stdio(stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    """Run line-delimited JSON-RPC 2.0 MCP server over stdio."""
    in_stream = stdin or sys.stdin
    out_stream = stdout or sys.stdout

    for raw_line in in_stream:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            out_stream.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
            out_stream.flush()
            continue

        if not isinstance(req, dict):
            continue
        resp = handle_mcp_request(req)
        if resp is not None:
            out_stream.write(json.dumps(resp, ensure_ascii=False) + "\n")
            out_stream.flush()
    return 0
