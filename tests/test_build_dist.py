import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_dist


def test_build_nuitka_command_includes_required_flags() -> None:
    cmd = build_dist.build_nuitka_command()
    joined = " ".join(cmd)
    assert "--standalone" in cmd
    assert "--enable-plugin=pyside6" in cmd
    assert "--include-package=winrobo" in cmd
    assert "--include-package=pyside6_dark_theme" in cmd
    assert "--include-package=pyside6_base_main_window" in cmd
    assert "--include-package=onnxruntime" in cmd
    assert "--include-module=json" in joined
    assert "--windows-icon-from-ico=" in joined


def test_dry_run_exits_zero() -> None:
    assert build_dist.main(["--dry-run"]) == 0


def test_package_dist_zip_lightweight_and_bundled(tmp_path: Path) -> None:
    standalone = tmp_path / "main.dist"
    standalone.mkdir()
    (standalone / "WinRobo.exe").write_bytes(b"MZ_FAKE_EXE")
    (standalone / "python312.dll").write_bytes(b"FAKE_DLL")

    models = tmp_path / "models"
    (models / "icon_detect").mkdir(parents=True)
    (models / "icon_detect" / "model.onnx").write_bytes(b"FAKE_ONNX")

    dist = tmp_path / "dist"
    z_light = build_dist.package_dist_zip(
        standalone, dist_dir=dist, version="0.1.0", bundle_models=False, models_dir=models
    )
    with zipfile.ZipFile(z_light) as zf:
        names = set(zf.namelist())
        assert "WinRobo-0.1.0-win64/WinRobo.exe" in names
        assert "WinRobo-0.1.0-win64/README_DIST.txt" in names
        assert "WinRobo-0.1.0-win64/LICENSE" in names
        assert "WinRobo-0.1.0-win64/THIRD_PARTY_LICENSES.txt" in names
        assert not any("model.onnx" in n for n in names)

    z_full = build_dist.package_dist_zip(
        standalone, dist_dir=dist, version="0.1.0", bundle_models=True, models_dir=models
    )
    with zipfile.ZipFile(z_full) as zf:
        names = set(zf.namelist())
        assert "WinRobo-0.1.0-win64/models/icon_detect/model.onnx" in names
