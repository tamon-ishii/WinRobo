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
class LLMProviderSettings:
    provider: str = "local"  # "local" | "openai" | "gemini" | "claude"
    model: str = "qwen2.5-coder"
    api_key: str = ""
    base_url: str = ""
    temperature: float = 0.2
    timeout_seconds: float = 60.0
    offline_mode: bool = True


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
class AppSettings:
    offline_mode: bool = True
    minimize_to_tray_on_close: bool = True
    start_minimized: bool = False
    default_concurrency_policy: str = "queue"  # "queue" | "skip"
    default_timeout_seconds: float = 5.0
    llm: LLMProviderSettings = field(default_factory=LLMProviderSettings)
    vision: VisionSettings = field(default_factory=VisionSettings)

    def resolved_models_dir(self, base_dir: Path | None = None) -> Path:
        if self.vision.models_dir:
            return Path(self.vision.models_dir)
        return (base_dir or default_data_dir()) / "models"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppSettings:
        llm_raw = data.get("llm") or {}
        vision_raw = data.get("vision") or {}
        llm = LLMProviderSettings(
            **{k: v for k, v in llm_raw.items() if k in LLMProviderSettings.__dataclass_fields__}
        )
        vision = VisionSettings(
            **{k: v for k, v in vision_raw.items() if k in VisionSettings.__dataclass_fields__}
        )
        top = {
            k: v
            for k, v in data.items()
            if k in cls.__dataclass_fields__ and k not in ("llm", "vision")
        }
        return cls(**top, llm=llm, vision=vision)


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
