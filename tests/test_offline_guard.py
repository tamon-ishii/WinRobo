"""Verify strict zero-external-network guarantee in default offline mode."""

from pathlib import Path

import pytest

from winrobo.config.settings import AppSettings
from winrobo.core.errors import ProviderConfigError
from winrobo.vision.model_manager import OnnxModelManager


def test_default_settings_are_strictly_offline() -> None:
    s = AppSettings()
    assert s.offline_mode is True


def test_offline_mode_blocks_online_model_download(tmp_path: Path) -> None:
    mgr = OnnxModelManager(models_dir=tmp_path / "models", offline_mode=True)
    with pytest.raises(ProviderConfigError, match="offline mode"):
        mgr.download_icon_detect()
    with pytest.raises(ProviderConfigError, match="offline mode"):
        mgr.download_icon_caption()
