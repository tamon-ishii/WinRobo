"""Local ONNX model management for OmniParser v2."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
from typing import Callable, Literal
import zipfile

import onnxruntime as ort

from winrobo.config.settings import VisionSettings, default_data_dir
from winrobo.core.errors import ModelMissingError, ProviderConfigError

# Enforce offline-by-default for Hugging Face / telemetry libraries during runtime
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")


@dataclass(frozen=True)
class ModelStatus:
    models_dir: Path
    icon_detect_path: Path
    icon_detect_ready: bool
    icon_caption_dir: Path
    icon_caption_ready: bool
    available_providers: list[str]


def resolve_execution_providers(preferred: str = "auto") -> list[str]:
    """Resolve ONNX Runtime execution providers based on user preference and availability."""
    available = list(ort.get_available_providers())
    pref = preferred.lower().strip()
    if pref == "cpu":
        return ["CPUExecutionProvider"]
    if pref == "dml":
        return [p for p in ("DmlExecutionProvider", "CPUExecutionProvider") if p in available] or [
            "CPUExecutionProvider"
        ]
    if pref == "cuda":
        return [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider") if p in available] or [
            "CPUExecutionProvider"
        ]
    # auto: prefer DirectML on Windows, then CUDA, then CPU
    ordered = ["DmlExecutionProvider", "CUDAExecutionProvider", "CPUExecutionProvider"]
    selected = [p for p in ordered if p in available]
    return selected or ["CPUExecutionProvider"]


class OnnxModelManager:
    """Manages local ONNX model paths, validation, and optional downloads."""

    ICON_DETECT_CANDIDATES = ("model.onnx", "onnx/model.onnx", "icon_detect.onnx")
    CAPTION_REQUIRED = ("tokenizer.json",)
    CAPTION_ONNX_CANDIDATES = (
        "vision_encoder.onnx",
        "onnx/vision_encoder.onnx",
        "onnx/vision_encoder_q4.onnx",
    )

    def __init__(
        self,
        models_dir: Path | None = None,
        vision_settings: VisionSettings | None = None,
        *,
        offline_mode: bool = True,
    ) -> None:
        self.settings = vision_settings or VisionSettings()
        self.offline_mode = offline_mode
        if models_dir is not None:
            self.models_dir = Path(models_dir)
        elif self.settings.models_dir:
            self.models_dir = Path(self.settings.models_dir)
        else:
            self.models_dir = default_data_dir() / "models"

    @property
    def icon_detect_dir(self) -> Path:
        return self.models_dir / "icon_detect"

    @property
    def icon_caption_dir(self) -> Path:
        return self.models_dir / "icon_caption"

    def find_icon_detect_model(self) -> Path | None:
        for rel in self.ICON_DETECT_CANDIDATES:
            candidate = self.icon_detect_dir / rel
            if candidate.is_file():
                return candidate
        if self.icon_detect_dir.is_dir():
            onnx_files = sorted(self.icon_detect_dir.rglob("*.onnx"))
            if onnx_files:
                return onnx_files[0]
        return None

    def ensure_icon_detect_model(self) -> Path:
        found = self.find_icon_detect_model()
        if found is None:
            raise ModelMissingError(
                model_name="OmniParser-v2.0_icon_detect (ONNX)",
                expected_path=str(self.icon_detect_dir / "model.onnx"),
                hint=(
                    f"Download from Hugging Face ({self.settings.icon_detect_repo}) "
                    "via Settings -> Download ONNX Models, or place model.onnx in that folder."
                ),
            )
        return found

    def is_icon_caption_ready(self) -> bool:
        if not self.icon_caption_dir.is_dir():
            return False
        has_tokenizer = (self.icon_caption_dir / "tokenizer.json").is_file()
        has_onnx = any(self.icon_caption_dir.rglob("*.onnx"))
        return has_tokenizer and has_onnx

    def ensure_icon_caption_dir(self) -> Path:
        if not self.is_icon_caption_ready():
            raise ModelMissingError(
                model_name="OmniParser-v2.0_icon_caption (Florence-2 ONNX)",
                expected_path=str(self.icon_caption_dir),
                hint=(
                    f"Download from Hugging Face ({self.settings.icon_caption_repo}) "
                    "via Settings -> Download ONNX Models."
                ),
            )
        return self.icon_caption_dir

    def status(self) -> ModelStatus:
        detect_path = self.find_icon_detect_model()
        return ModelStatus(
            models_dir=self.models_dir,
            icon_detect_path=detect_path or (self.icon_detect_dir / "model.onnx"),
            icon_detect_ready=detect_path is not None,
            icon_caption_dir=self.icon_caption_dir,
            icon_caption_ready=self.is_icon_caption_ready(),
            available_providers=list(ort.get_available_providers()),
        )

    def download_icon_detect(
        self,
        progress_cb: Callable[[str], None] | None = None,
    ) -> Path:
        """Download OmniParser v2 icon_detect ONNX model from Hugging Face (blocked in offline mode)."""
        if self.offline_mode:
            raise ProviderConfigError(
                "Model download is blocked in offline mode. Place local ONNX models in "
                f"'{self.icon_detect_dir}' or disable offline mode explicitly."
            )
        from huggingface_hub import snapshot_download

        self.icon_detect_dir.mkdir(parents=True, exist_ok=True)
        if progress_cb:
            progress_cb(f"Downloading {self.settings.icon_detect_repo}...")
        snapshot_download(
            repo_id=self.settings.icon_detect_repo,
            local_dir=str(self.icon_detect_dir),
            allow_patterns=["*.onnx", "*.json"],
        )
        return self.ensure_icon_detect_model()

    def download_icon_caption(
        self,
        progress_cb: Callable[[str], None] | None = None,
    ) -> Path:
        """Download OmniParser v2 Florence-2 icon_caption ONNX models (blocked in offline mode)."""
        if self.offline_mode:
            raise ProviderConfigError(
                "Model download is blocked in offline mode. Place local ONNX models in "
                f"'{self.icon_caption_dir}' or disable offline mode explicitly."
            )
        from huggingface_hub import snapshot_download

        self.icon_caption_dir.mkdir(parents=True, exist_ok=True)
        if progress_cb:
            progress_cb(f"Downloading {self.settings.icon_caption_repo}...")
        snapshot_download(
            repo_id=self.settings.icon_caption_repo,
            local_dir=str(self.icon_caption_dir),
            allow_patterns=[
                "tokenizer.json",
                "config.json",
                "preprocessor_config.json",
                "onnx/*vision_encoder*.onnx",
                "onnx/*embed_tokens*.onnx",
                "onnx/*encoder_model*.onnx",
                "onnx/*decoder_model*.onnx",
            ],
        )
        return self.ensure_icon_caption_dir()

    def import_local_models(
        self,
        source: Path,
        *,
        target_slot: Literal["auto", "icon_detect", "icon_caption"] = "auto",
    ) -> list[Path]:
        """Offline import of ONNX models from a local folder, .onnx file, or .zip archive."""
        src = Path(source)
        if not src.exists():
            raise FileNotFoundError(f"Model source not found: {src}")

        imported: list[Path] = []
        if src.is_file() and src.suffix.lower() == ".zip":
            dest_root = (
                self.models_dir
                if target_slot == "auto"
                else (self.icon_detect_dir if target_slot == "icon_detect" else self.icon_caption_dir)
            )
            dest_root.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(src) as zf:
                for member in zf.namelist():
                    if member.endswith("/"):
                        continue
                    out = dest_root / member
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(zf.read(member))
                    imported.append(out)
            return imported

        if src.is_file() and src.suffix.lower() == ".onnx":
            self.icon_detect_dir.mkdir(parents=True, exist_ok=True)
            dest = self.icon_detect_dir / src.name
            shutil.copy2(src, dest)
            return [dest]

        if src.is_dir():
            if target_slot == "auto":
                if (src / "icon_detect").is_dir() or (src / "icon_caption").is_dir():
                    dest_root = self.models_dir
                elif (src / "tokenizer.json").is_file():
                    dest_root = self.icon_caption_dir
                else:
                    dest_root = self.icon_detect_dir
            elif target_slot == "icon_detect":
                dest_root = self.icon_detect_dir
            else:
                dest_root = self.icon_caption_dir

            for item in src.rglob("*"):
                if item.is_file():
                    rel = item.relative_to(src)
                    dest = dest_root / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, dest)
                    imported.append(dest)
            return imported

        raise ValueError(f"Unsupported model import source: {src}")
