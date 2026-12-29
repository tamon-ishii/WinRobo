"""Unified local ONNX OmniParser v2 pipeline (OCR + YOLOv8 + Florence-2)."""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Sequence

from PIL import Image

from winrobo.config.settings import VisionSettings
from winrobo.vision.florence_captioner import FlorenceOnnxCaptioner
from winrobo.vision.model_manager import OnnxModelManager, resolve_execution_providers
from winrobo.vision.ocr_engine import OcrTextBox, RapidOcrEngine
from winrobo.vision.yolo_detector import DetectedBox, YoloOnnxDetector


@dataclass(frozen=True)
class VisualElement:
    label: str
    source: str  # "ocr" | "icon_caption" | "icon_box"
    bbox: tuple[int, int, int, int]  # absolute screen (x1, y1, x2, y2)
    confidence: float

    @property
    def center(self) -> tuple[int, int]:
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)


def _overlap_ratio(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    ix1 = max(a[0], b[0])
    iy1 = max(a[1], b[1])
    ix2 = min(a[2], b[2])
    iy2 = min(a[3], b[3])
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    if inter == 0:
        return 0.0
    area_a = max(1, (a[2] - a[0]) * (a[3] - a[1]))
    return inter / area_a


def match_score(query: str, candidate: str) -> float:
    """Compute a normalized [0, 1] similarity score between a query and an element label."""
    q = query.strip().lower()
    c = candidate.strip().lower()
    if not q or not c:
        return 0.0
    if q == c:
        return 1.0
    if q in c:
        return 0.90 + 0.08 * (len(q) / max(1, len(c)))
    if c in q:
        return 0.75 * (len(c) / max(1, len(q)))
    return SequenceMatcher(None, q, c).ratio()


class OmniParserOnnxPipeline:
    """Pure-ONNX local OmniParser pipeline with Lazy Captioning optimization."""

    def __init__(
        self,
        *,
        model_manager: OnnxModelManager | None = None,
        vision_settings: VisionSettings | None = None,
        ocr_engine: RapidOcrEngine | None = None,
        yolo_detector: YoloOnnxDetector | None = None,
        captioner: FlorenceOnnxCaptioner | None = None,
    ) -> None:
        self.settings = vision_settings or VisionSettings()
        self.model_manager = model_manager or OnnxModelManager(vision_settings=self.settings)
        self.providers = resolve_execution_providers(self.settings.execution_provider)
        self._ocr = ocr_engine
        self._yolo = yolo_detector
        self._captioner = captioner

    def _get_ocr(self) -> RapidOcrEngine:
        if self._ocr is None:
            self._ocr = RapidOcrEngine()
        return self._ocr

    def _get_yolo(self) -> YoloOnnxDetector:
        if self._yolo is None:
            model_path = self.model_manager.ensure_icon_detect_model()
            self._yolo = YoloOnnxDetector(
                model_path=model_path,
                providers=self.providers,
                confidence_threshold=self.settings.confidence_threshold,
                iou_threshold=self.settings.iou_threshold,
            )
        return self._yolo

    def _get_captioner(self) -> FlorenceOnnxCaptioner | None:
        if self._captioner is not None:
            return self._captioner
        if not self.model_manager.is_icon_caption_ready():
            return None
        self._captioner = FlorenceOnnxCaptioner(
            model_dir=self.model_manager.icon_caption_dir,
            providers=self.providers,
        )
        return self._captioner

    def parse(
        self,
        image: Image.Image,
        *,
        offset: tuple[int, int] = (0, 0),
        query: str | None = None,
        require_icon_detect: bool = False,
    ) -> list[VisualElement]:
        """Parse UI elements from an image using local ONNX OCR + YOLO + Florence-2."""
        ox, oy = offset
        elements: list[VisualElement] = []

        # Step 1: Fast local ONNX OCR
        ocr_boxes: list[OcrTextBox] = self._get_ocr().recognize(image)
        for box in ocr_boxes:
            elements.append(
                VisualElement(
                    label=box.text,
                    source="ocr",
                    bbox=(box.x1 + ox, box.y1 + oy, box.x2 + ox, box.y2 + oy),
                    confidence=box.confidence,
                )
            )

        # Lazy Captioning: if query already matches OCR strongly, skip heavy YOLO/Florence-2
        if query and self.settings.lazy_captioning:
            best_ocr = self.select_best(elements, query)
            if best_ocr is not None and match_score(query, best_ocr.label) >= 0.85:
                return elements

        # Step 2: YOLOv8 ONNX icon detection
        if require_icon_detect or self._yolo is not None or self.model_manager.find_icon_detect_model():
            yolo_boxes: list[DetectedBox] = self._get_yolo().detect(image)
        else:
            yolo_boxes = []

        captioner = self._get_captioner()
        ocr_local_bboxes = [(b.x1, b.y1, b.x2, b.y2) for b in ocr_boxes]

        for idx, box in enumerate(yolo_boxes):
            local_bbox = (box.x1, box.y1, box.x2, box.y2)
            # Skip icons that are mostly covered by an already-extracted OCR box
            if any(_overlap_ratio(local_bbox, ob) > 0.65 for ob in ocr_local_bboxes):
                continue

            abs_bbox = (box.x1 + ox, box.y1 + oy, box.x2 + ox, box.y2 + oy)
            if captioner is not None:
                crop = image.crop(local_bbox)
                desc = captioner.caption(crop)
                if desc:
                    elements.append(
                        VisualElement(
                            label=desc,
                            source="icon_caption",
                            bbox=abs_bbox,
                            confidence=box.confidence,
                        )
                    )
                    continue

            elements.append(
                VisualElement(
                    label=f"icon_{idx}",
                    source="icon_box",
                    bbox=abs_bbox,
                    confidence=box.confidence,
                )
            )

        return elements

    @staticmethod
    def select_best(
        elements: Sequence[VisualElement],
        query: str,
        min_score: float = 0.6,
    ) -> VisualElement | None:
        best_elem: VisualElement | None = None
        best_score = 0.0
        for elem in elements:
            score = match_score(query, elem.label)
            if score > best_score:
                best_score = score
                best_elem = elem
        if best_elem is not None and best_score >= min_score:
            return best_elem
        return None

    def find_element(
        self,
        image: Image.Image,
        query: str,
        *,
        offset: tuple[int, int] = (0, 0),
        min_score: float = 0.6,
    ) -> VisualElement | None:
        elements = self.parse(image, offset=offset, query=query)
        return self.select_best(elements, query, min_score=min_score)
