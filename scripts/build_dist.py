"""Build standalone Windows EXE with Nuitka and package into a distributable Zip."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

USER_SCRIPT_STDLIB_MODULES = (
    "csv",
    "datetime",
    "json",
    "os",
    "pathlib",
    "random",
    "re",
    "shutil",
    "subprocess",
    "tempfile",
    "urllib",
    "uuid",
)

INCLUDE_PACKAGES = (
    "winrobo",
    "pyside6_dark_theme",
    "pyside6_base_main_window",
    "pywinauto",
    "comtypes",
    "onnxruntime",
    "rapidocr_onnxruntime",
    "mss",
    "apscheduler",
    "tokenizers",
)

INCLUDE_PACKAGE_DATA = (
    "winrobo",
    "pyside6_base_main_window",
    "rapidocr_onnxruntime",
)

APP_ICO_PATH = ROOT_DIR / "src" / "winrobo" / "assets" / "winrobo_icon.ico"


def read_project_version(pyproject_path: Path = ROOT_DIR / "pyproject.toml") -> str:
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    return str(data["project"]["version"])


def build_nuitka_command(
    *,
    python_exe: str = sys.executable,
    entry_script: Path = ROOT_DIR / "main.py",
    output_dir: Path = ROOT_DIR / "build" / "nuitka",
    console_mode: str = "attach",
) -> list[str]:
    cmd = [
        python_exe,
        "-m",
        "nuitka",
        "--standalone",
        "--assume-yes-for-downloads",
        f"--windows-console-mode={console_mode}",
        "--enable-plugin=pyside6",
        "--nofollow-import-to=pytest",
        "--output-filename=WinRobo.exe",
        f"--output-dir={output_dir}",
    ]
    if APP_ICO_PATH.is_file():
        cmd.append(f"--windows-icon-from-ico={APP_ICO_PATH}")
    for pkg in INCLUDE_PACKAGES:
        cmd.append(f"--include-package={pkg}")
    for pkg in INCLUDE_PACKAGE_DATA:
        cmd.append(f"--include-package-data={pkg}")
    for mod in USER_SCRIPT_STDLIB_MODULES:
        cmd.append(f"--include-module={mod}")
    cmd.append(str(entry_script))
    return cmd


def package_dist_zip(
    standalone_dir: Path,
    *,
    dist_dir: Path,
    version: str,
    bundle_models: bool = False,
    models_dir: Path | None = None,
) -> Path:
    """Package Nuitka standalone output into dist/WinRobo-<version>-win64.zip."""
    if not standalone_dir.is_dir():
        raise FileNotFoundError(f"Standalone build directory not found: {standalone_dir}")

    dist_dir.mkdir(parents=True, exist_ok=True)
    archive_root = f"WinRobo-{version}-win64"
    zip_path = dist_dir / f"{archive_root}.zip"

    readme_text = (
        f"WinRobo v{version} (Windows x64 Standalone)\n"
        "==========================================\n"
        "- WinRobo.exe を起動するとタスクトレイ常駐 GUI が開きます。\n"
        "- WinRobo.exe --minimized でトレイ最小化起動できます。\n"
        "- WinRobo.exe --run-script <script.py> [--json] で外部 Python スクリプトを内蔵 exec() で実行できます。\n"
        "- WinRobo.exe --inspect-ui --window <title> --json で UIA UIMap / ボタン一覧を取得できます。\n"
        "- WinRobo.exe --mcp でローカル stdio MCP サーバーとして起動できます。\n"
        "- WinRobo.exe --ai-manual で AI スクリプト実装マニュアルを表示できます。\n"
        "- WinRobo.exe --licenses または同梱の THIRD_PARTY_LICENSES.txt でサードパーティ OSS ライセンスを確認できます。\n"
    )

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(standalone_dir.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(standalone_dir)
                zf.write(file_path, arcname=f"{archive_root}/{rel.as_posix()}")

        zf.writestr(f"{archive_root}/README_DIST.txt", readme_text.encode("utf-8"))

        for meta_file in ("LICENSE", "THIRD_PARTY_LICENSES.txt"):
            src_meta = ROOT_DIR / meta_file
            if src_meta.is_file():
                zf.write(src_meta, arcname=f"{archive_root}/{meta_file}")

        if bundle_models and models_dir is not None and models_dir.is_dir():
            for model_file in sorted(models_dir.rglob("*")):
                if model_file.is_file():
                    rel = model_file.relative_to(models_dir)
                    zf.write(model_file, arcname=f"{archive_root}/models/{rel.as_posix()}")

    return zip_path


def run_exe_smoke_test(exe_path: Path) -> None:
    """Verify the built WinRobo.exe can execute an external Python script via exec()."""
    if not exe_path.is_file():
        raise FileNotFoundError(f"Built executable not found: {exe_path}")

    with tempfile.TemporaryDirectory(prefix="winrobo_exe_smoke_") as tmp:
        tmp_dir = Path(tmp)
        marker = tmp_dir / "smoke_result.txt"
        script = tmp_dir / "smoke.py"
        script.write_text(
            "import json, pathlib\n"
            "import winrobo as wr\n"
            "from PIL import Image\n"
            "from pywinauto import Desktop\n"
            "from winrobo.mcp_server import handle_mcp_request\n"
            "from winrobo.vision.ocr_engine import RapidOcrEngine\n"
            "wins = Desktop(backend='uia').windows()\n"
            "ocr_res = RapidOcrEngine().recognize(Image.new('RGB', (64, 32)))\n"
            "mcp_ok = handle_mcp_request({'jsonrpc': '2.0', 'id': 1, 'method': 'ping'}) is not None\n"
            f"pathlib.Path({str(marker)!r}).write_text(json.dumps({{'ok': True, 'ver': wr.__version__, 'windows': len(wins), 'ocr': isinstance(ocr_res, list), 'mcp': mcp_ok}}), encoding='utf-8')\n"
            "print('NUITKA_EXEC_SMOKE_OK')\n",
            encoding="utf-8",
        )
        proc = subprocess.run(
            [str(exe_path), "--run-script", str(script)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"Smoke test failed (rc={proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        if not marker.is_file():
            raise RuntimeError(
                f"Smoke test did not write marker file {marker}.\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build WinRobo Nuitka standalone EXE & Zip")
    parser.add_argument("--dry-run", action="store_true", help="Print Nuitka command and exit")
    parser.add_argument("--bundle-models", action="store_true", help="Include local ONNX models in Zip")
    parser.add_argument("--models-dir", type=Path, default=None, help="Path to cached ONNX models")
    parser.add_argument("--output-dir", type=Path, default=ROOT_DIR / "build" / "nuitka")
    parser.add_argument("--dist-dir", type=Path, default=ROOT_DIR / "dist")
    parser.add_argument(
        "--console-mode",
        choices=("disable", "attach", "force"),
        default="attach",
        help="Nuitka Windows console mode ('attach' hides console for GUI and outputs stdout for CLI)",
    )
    parser.add_argument("--skip-smoke-test", action="store_true", help="Skip post-build EXE test")
    args = parser.parse_args(argv)

    version = read_project_version()
    cmd = build_nuitka_command(
        output_dir=args.output_dir,
        console_mode=args.console_mode,
    )
    print("Nuitka command:")
    print(" ".join(cmd))

    if args.dry_run:
        return 0

    args.output_dir.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(cmd, cwd=str(ROOT_DIR))
    if res.returncode != 0:
        return res.returncode

    standalone_dir = args.output_dir / "main.dist"
    exe_path = standalone_dir / "WinRobo.exe"
    if not args.skip_smoke_test:
        print(f"Running EXE smoke test on {exe_path} ...")
        run_exe_smoke_test(exe_path)
        print("EXE smoke test PASSED!")

    models_dir = args.models_dir
    if args.bundle_models and models_dir is None:
        from winrobo.config.settings import default_data_dir

        models_dir = default_data_dir() / "models"

    zip_path = package_dist_zip(
        standalone_dir,
        dist_dir=args.dist_dir,
        version=version,
        bundle_models=args.bundle_models,
        models_dir=models_dir,
    )
    print(f"Created distributable Zip: {zip_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
