"""Application settings persistence for WinRobo."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def default_data_dir() -> Path:
    """Return the default writable data directory for WinRobo."""
    override = os.environ.get("WINROBO_DATA_DIR")
    if override:
        return Path(override)
    appdata = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "WinRobo"
    return Path.home() / ".winrobo"


@dataclass
class VisionSettings:
    execution_provider: str = "auto"  # "auto" | "dml" | "cuda" | "cpu"
    models_dir: str = ""
    icon_detect_repo: str = "onnx-community/OmniParser-v2.0_icon_detect"
    icon_caption_repo: str = "onnx-community/OmniParser-v2.0_icon_caption"
    lazy_captioning: bool = True
    confidence_threshold: float = 0.25
    iou_threshold: float = 0.45


@dataclass
class McpSettings:
    provider: str = "agy"  # "agy" | "codex" | "claude" | "gemini" | "custom"
    command: str = "agy"
    extra_args: str = ""
    working_dir: str = ""
    auto_mcp_config: bool = True
    include_ai_manual: bool = True
    auto_apply_script: bool = False


@dataclass
class AppSettings:
    offline_mode: bool = True
    minimize_to_tray_on_close: bool = True
    start_minimized: bool = False
    default_concurrency_policy: str = "queue"  # "queue" | "skip"
    default_timeout_seconds: float = 5.0
    theme_config: dict[str, Any] = field(default_factory=dict)
    vision: VisionSettings = field(default_factory=VisionSettings)
    mcp: McpSettings = field(default_factory=McpSettings)

    def resolved_models_dir(self, base_dir: Path | None = None) -> Path:
        if self.vision.models_dir:
            return Path(self.vision.models_dir)
        return (base_dir or default_data_dir()) / "models"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppSettings:
        vision_raw = data.get("vision") or {}
        vision = VisionSettings(
            **{k: v for k, v in vision_raw.items() if k in VisionSettings.__dataclass_fields__}
        )
        mcp_raw = data.get("mcp") or {}
        mcp = McpSettings(
            **{k: v for k, v in mcp_raw.items() if k in McpSettings.__dataclass_fields__}
        )
        top = {
            k: v
            for k, v in data.items()
            if k in cls.__dataclass_fields__ and k not in {"vision", "mcp"}
        }
        return cls(**top, vision=vision, mcp=mcp)


class SettingsManager:
    """Loads and saves AppSettings to a JSON file."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (default_data_dir() / "settings.json")

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return AppSettings.from_dict(raw)
        except (OSError, json.JSONDecodeError):
            pass
        return AppSettings()

    def save(self, settings: AppSettings) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(settings.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return self.path
