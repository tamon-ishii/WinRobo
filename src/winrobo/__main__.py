"""Module entrypoint (`python -m winrobo`) supporting GUI and AI CLI modes."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="winrobo", description="WinRobo automation suite")
    parser.add_argument("--run-script", type=Path, help="Execute a Python automation script via exec()")
    parser.add_argument("--run-code", type=str, default=None, help="Execute inline Python code via exec()")
    parser.add_argument("--check-script", type=Path, default=None, help="Syntax-check a script")
    parser.add_argument("--ai-manual", action="store_true", help="Print bundled AI scripting manual")
    parser.add_argument("--licenses", action="store_true", help="Print third-party OSS license notices")
    parser.add_argument("--export-ai-manual", type=Path, default=None, help="Export AI scripting manual")
    parser.add_argument("--list-windows", action="store_true", help="List visible windows")
    parser.add_argument("--inspect-screen", action="store_true", help="Inspect UI elements via ONNX")
    parser.add_argument("--inspect-ui", action="store_true", help="Inspect native UIA elements (UIMap)")
    parser.add_argument("--control-type", type=str, default=None, help="Filter UIA control_type for --inspect-ui")
    parser.add_argument("--include-ui", action="store_true", help="Include native UIA elements in --inspect-screen")
    parser.add_argument("--window", type=str, default=None, help="Target window title for --inspect-screen / --inspect-ui")
    parser.add_argument("--mcp", action="store_true", help="Run local stdio MCP server")
    parser.add_argument("--data-dir", type=Path, default=None, help="Override WinRobo data directory")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--minimized", action="store_true", help="Start minimized to system tray")
    args = parser.parse_args(argv)

    from winrobo.cli import run_cli_action

    cli_rc = run_cli_action(args)
    if cli_rc is not None:
        return cli_rc

    from winrobo.gui.app import run_gui

    return run_gui(start_minimized=args.minimized, data_dir=args.data_dir)


if __name__ == "__main__":
    sys.exit(main())

