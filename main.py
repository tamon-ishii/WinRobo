"""WinRobo executable entrypoint (GUI + Nuitka-compatible --run-script worker)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Enforce zero outbound telemetry / network calls by default at runtime
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("DO_NOT_TRACK", "1")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="WinRobo",
        description="WinRobo Windows Automation (Tray GUI + AI-friendly CLI)",
    )
    parser.add_argument(
        "--run-script",
        type=Path,
        help="Execute a Python automation script via embedded exec() runtime",
    )
    parser.add_argument(
        "--run-code",
        type=str,
        default=None,
        help="Execute inline Python automation code via embedded exec() runtime",
    )
    parser.add_argument(
        "--check-script",
        type=Path,
        default=None,
        help="Validate a Python automation script syntax without executing it",
    )
    parser.add_argument(
        "--ai-manual",
        action="store_true",
        help="Print the bundled AI scripting manual to stdout",
    )
    parser.add_argument(
        "--licenses",
        action="store_true",
        help="Print third-party open source software license notices",
    )
    parser.add_argument(
        "--export-ai-manual",
        type=Path,
        default=None,
        help="Export the bundled AI scripting manual to a markdown file",
    )
    parser.add_argument(
        "--list-windows",
        action="store_true",
        help="List currently visible Windows titles and HWNDs",
    )
    parser.add_argument(
        "--inspect-screen",
        action="store_true",
        help="Parse visible UI elements via local ONNX OmniParser/OCR",
    )
    parser.add_argument(
        "--inspect-ui",
        action="store_true",
        help="Inspect native Windows UIA elements (UIMap / buttons) for a window",
    )
    parser.add_argument(
        "--control-type",
        type=str,
        default=None,
        help="Filter UIA control_type for --inspect-ui (e.g. Button, Edit, MenuItem)",
    )
    parser.add_argument(
        "--include-ui",
        action="store_true",
        help="Also include native UIA elements in --inspect-screen output",
    )
    parser.add_argument(
        "--window",
        type=str,
        default=None,
        help="Target window title for --inspect-screen or --inspect-ui",
    )
    parser.add_argument(
        "--mcp",
        action="store_true",
        help="Run WinRobo as a local stdio MCP (Model Context Protocol) server",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output CLI results as structured JSON for AI agents",
    )
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Start minimized to the Windows system tray",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Override WinRobo data directory",
    )
    args = parser.parse_args(argv)

    from winrobo.cli import run_cli_action

    cli_rc = run_cli_action(args)
    if cli_rc is not None:
        return cli_rc

    from winrobo.gui.app import run_gui

    entry = Path(__file__).resolve() if not getattr(sys, "frozen", False) else None
    return run_gui(
        start_minimized=args.minimized,
        data_dir=args.data_dir,
        entry_script=entry,
    )


if __name__ == "__main__":
    sys.exit(main())
