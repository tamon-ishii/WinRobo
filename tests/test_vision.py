from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, ImageDraw

from winrobo.config.settings import VisionSettings
from winrobo.core.errors import ModelMissingError
from winrobo.vision.florence_captioner import FlorenceOnnxCaptioner
from winrobo.vision.model_manager import OnnxModelManager, resolve_execution_providers
from winrobo.vision.ocr_engine import OcrTextBox, RapidOcrEngine
from winrobo.vision.pipeline import OmniParserOnnxPipeline
from winrobo.vision.yolo_detector import YoloOnnxDetector


class FakeYoloSession:
    def get_inputs(self):
        return [SimpleNamespace(name="images")]

    def run(self, _outputs, _feeds):
        # (1, 5, 2): two boxes in 640x640 letterbox space, overlapping -> NMS keeps higher score
        preds = np.array(
            [
                [
                    [320.0, 322.0, 100.0],  # cx
                    [320.0, 322.0, 100.0],  # cy
                    [80.0, 80.0, 40.0],  # w
                    [40.0, 40.0, 40.0],  # h
                    [0.92, 0.70, 0.10],  # score (3rd below threshold)
                ]
            ],
            dtype=np.float32,
        )
        return [preds]


def test_model_manager_missing_raises(tmp_path: Path) -> None:
    mgr = OnnxModelManager(models_dir=tmp_path / "models")
    status = mgr.status()
    assert status.icon_detect_ready is False
    assert status.icon_caption_ready is False
    with pytest.raises(ModelMissingError) as exc:
        mgr.ensure_icon_detect_model()
    assert "OmniParser" in str(exc.value)


def test_model_manager_detects_present_files(tmp_path: Path) -> None:
    models_dir = tmp_path / "models"
    (models_dir / "icon_detect").mkdir(parents=True)
    (models_dir / "icon_detect" / "model.onnx").write_bytes(b"fake")
    (models_dir / "icon_caption" / "onnx").mkdir(parents=True)
    (models_dir / "icon_caption" / "tokenizer.json").write_text("{}", encoding="utf-8")
    (models_dir / "icon_caption" / "onnx" / "vision_encoder.onnx").write_bytes(b"fake")

    mgr = OnnxModelManager(models_dir=models_dir)
    assert mgr.ensure_icon_detect_model().name == "model.onnx"
    assert mgr.ensure_icon_caption_dir() == models_dir / "icon_caption"
    assert "CPUExecutionProvider" in resolve_execution_providers("cpu")


def test_yolo_detector_nms_and_coordinates() -> None:
    img = Image.new("RGB", (640, 640), (255, 255, 255))
    det = YoloOnnxDetector(session=FakeYoloSession(), confidence_threshold=0.25, iou_threshold=0.45)
    boxes = det.detect(img)
    assert len(boxes) == 1
    assert boxes[0].x1 == 280
    assert boxes[0].y1 == 300
    assert boxes[0].x2 == 360
    assert boxes[0].y2 == 340
    assert boxes[0].confidence == pytest.approx(0.92, abs=1e-3)


def test_rapidocr_real_onnx_inference_on_rendered_text() -> None:
    img = Image.new("RGB", (320, 100), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    # Draw large clear block text using default bitmap font scaled up
    small = Image.new("RGB", (80, 24), (255, 255, 255))
    ImageDraw.Draw(small).text((6, 6), "SUBMIT", fill=(0, 0, 0))
    big = small.resize((240, 72), Image.Resampling.NEAREST)
    img.paste(big, (40, 14))

    ocr = RapidOcrEngine()
    boxes = ocr.recognize(img)
    assert any("submit" in b.text.lower() for b in boxes)


def test_pipeline_lazy_captioning_skips_florence_when_ocr_matches(tmp_path: Path) -> None:
    caption_calls = 0

    def fake_caption(_crop: Image.Image) -> str:
        nonlocal caption_calls
        caption_calls += 1
        return "settings gear icon"

    fake_ocr = RapidOcrEngine(
        engine=lambda _arr: ([[[[10, 10], [90, 10], [90, 40], [10, 40]], "Save", 0.99]], None)
    )
    fake_yolo = YoloOnnxDetector(session=FakeYoloSession())
    fake_cap = FlorenceOnnxCaptioner(caption_fn=fake_caption)

    pipe = OmniParserOnnxPipeline(
        model_manager=OnnxModelManager(models_dir=tmp_path),
        vision_settings=VisionSettings(lazy_captioning=True),
        ocr_engine=fake_ocr,
        yolo_detector=fake_yolo,
        captioner=fake_cap,
    )

    img = Image.new("RGB", (640, 640), (255, 255, 255))
    # Query matches OCR -> Florence-2 must NOT be called
    elem = pipe.find_element(img, "Save", offset=(100, 200))
    assert elem is not None
    assert elem.source == "ocr"
    assert elem.center == (150, 225)
    assert caption_calls == 0

    # Query does NOT match OCR -> falls through to YOLO + Florence-2
    icon = pipe.find_element(img, "settings gear", offset=(100, 200))
    assert icon is not None
    assert icon.source == "icon_caption"
    assert icon.center == (420, 520)
    assert caption_calls == 1
