from pathlib import Path

from winrobo.config.settings import AppSettings, SettingsManager


def test_settings_defaults(tmp_path: Path) -> None:
    mgr = SettingsManager(tmp_path / "settings.json")
    s = mgr.load()
    assert s.offline_mode is True
    assert s.minimize_to_tray_on_close is True
    assert s.default_concurrency_policy == "queue"
    assert s.vision.execution_provider == "auto"
    assert s.vision.lazy_captioning is True


def test_settings_save_and_reload(tmp_path: Path) -> None:
    mgr = SettingsManager(tmp_path / "nested" / "settings.json")
    s = AppSettings(minimize_to_tray_on_close=False, default_concurrency_policy="skip")
    s.vision.execution_provider = "cpu"
    s.vision.models_dir = str(tmp_path / "custom_models")
    s.mcp.provider = "claude"
    s.mcp.command = "claude"
    s.mcp.extra_args = "--model sonnet"
    s.mcp.auto_apply_script = True

    mgr.save(s)
    loaded = mgr.load()
    assert loaded.minimize_to_tray_on_close is False
    assert loaded.default_concurrency_policy == "skip"
    assert loaded.vision.execution_provider == "cpu"
    assert loaded.resolved_models_dir() == tmp_path / "custom_models"
    assert loaded.mcp.provider == "claude"
    assert loaded.mcp.command == "claude"
    assert loaded.mcp.extra_args == "--model sonnet"
    assert loaded.mcp.auto_apply_script is True


def test_settings_ignores_unknown_fields(tmp_path: Path) -> None:
    p = tmp_path / "settings.json"
    p.write_text('{"unknown": 1, "llm": {"provider": "legacy"}, "vision": {"execution_provider": "cpu"}}', encoding="utf-8")
    loaded = SettingsManager(p).load()
    assert loaded.vision.execution_provider == "cpu"
