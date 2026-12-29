"""Module entrypoint (`python -m winrobo`) supporting `--run-script` worker mode."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="winrobo", description="WinRobo automation suite")
    parser.add_argument("--run-script", type=Path, help="Execute a Python automation script via exec()")
    parser.add_argument("--minimized", action="store_true", help="Start minimized to system tray")
    args = parser.parse_args(argv)

    if args.run_script is not None:
        from winrobo.core.runner import execute_script_file_cli

        return execute_script_file_cli(args.run_script)

    from winrobo.gui.app import run_gui

    return run_gui(start_minimized=args.minimized)


if __name__ == "__main__":
    sys.exit(main())
