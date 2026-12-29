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
    parser = argparse.ArgumentParser(prog="WinRobo", description="WinRobo Windows Automation")
    parser.add_argument(
        "--run-script",
        type=Path,
        help="Execute a Python automation script via embedded exec() runtime",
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

    if args.run_script is not None:
        from winrobo.core.runner import execute_script_file_cli

        return execute_script_file_cli(args.run_script)

    from winrobo.gui.app import run_gui

    entry = Path(__file__).resolve() if not getattr(sys, "frozen", False) else None
    return run_gui(
        start_minimized=args.minimized,
        data_dir=args.data_dir,
        entry_script=entry,
    )


if __name__ == "__main__":
    sys.exit(main())
