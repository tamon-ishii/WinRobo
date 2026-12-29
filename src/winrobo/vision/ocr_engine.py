"""Local ONNX OCR engine backed by rapidocr-onnxruntime."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from PIL import Image


@dataclass(frozen=True)
class OcrTextBox:
    text: str
    x1: int
    y1: int
    x2: int
    y2: int
    confidence: float

    @property
    def center(self) -> tuple[int, int]:
        return ((self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2)


class RapidOcrEngine:
    """Extracts text boxes from screenshots using RapidOCR (pure ONNX Runtime)."""

    def __init__(self, engine: Any | None = None) -> None:
        self._engine = engine

    def _get_engine(self) -> Any:
        if self._engine is None:
            from rapidocr_onnxruntime import RapidOCR

            self._engine = RapidOCR()
        return self._engine

    def recognize(self, image: Image.Image) -> list[OcrTextBox]:
        engine = self._get_engine()
        arr = np.asarray(image.convert("RGB"))
        result, _ = engine(arr)
        if not result:
            return []

        boxes: list[OcrTextBox] = []
        for item in result:
            if not item or len(item) < 3:
                continue
            poly, text, score = item[0], str(item[1]).strip(), float(item[2])
            if not text:
                continue
            xs = [float(pt[0]) for pt in poly]
            ys = [float(pt[1]) for pt in poly]
            boxes.append(
                OcrTextBox(
                    text=text,
                    x1=int(round(min(xs))),
                    y1=int(round(min(ys))),
                    x2=int(round(max(xs))),
                    y2=int(round(max(ys))),
                    confidence=score,
                )
            )
        return boxes
