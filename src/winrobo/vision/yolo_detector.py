"""YOLOv8 ONNX icon detector for OmniParser v2."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import onnxruntime as ort
from PIL import Image


@dataclass(frozen=True)
class DetectedBox:
    x1: int
    y1: int
    x2: int
    y2: int
    confidence: float
    class_id: int = 0

    @property
    def width(self) -> int:
        return max(0, self.x2 - self.x1)

    @property
    def height(self) -> int:
        return max(0, self.y2 - self.y1)

    @property
    def center(self) -> tuple[int, int]:
        return ((self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2)


def _letterbox(
    image: Image.Image, target_size: int = 640
) -> tuple[np.ndarray, float, tuple[int, int]]:
    orig_w, orig_h = image.size
    scale = min(target_size / max(1, orig_w), target_size / max(1, orig_h))
    new_w = max(1, int(round(orig_w * scale)))
    new_h = max(1, int(round(orig_h * scale)))
    resized = image.convert("RGB").resize((new_w, new_h), Image.Resampling.BILINEAR)

    canvas = Image.new("RGB", (target_size, target_size), (114, 114, 114))
    pad_x = (target_size - new_w) // 2
    pad_y = (target_size - new_h) // 2
    canvas.paste(resized, (pad_x, pad_y))

    arr = np.asarray(canvas, dtype=np.float32) / 255.0
    arr = np.transpose(arr, (2, 0, 1))[None, ...]  # (1, 3, H, W)
    return arr, scale, (pad_x, pad_y)


def _nms(boxes: np.ndarray, scores: np.ndarray, iou_threshold: float) -> list[int]:
    if len(boxes) == 0:
        return []
    x1 = boxes[:, 0]
    y1 = boxes[:, 1]
    x2 = boxes[:, 2]
    y2 = boxes[:, 3]
    areas = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)
    order = scores.argsort()[::-1]

    keep: list[int] = []
    while order.size > 0:
        i = int(order[0])
        keep.append(i)
        if order.size == 1:
            break
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
        union = areas[i] + areas[order[1:]] - inter + 1e-6
        iou = inter / union
        order = order[1:][iou <= iou_threshold]
    return keep


class YoloOnnxDetector:
    """Runs YOLOv8 ONNX icon detection using onnxruntime."""

    def __init__(
        self,
        model_path: Path | None = None,
        *,
        providers: list[str] | None = None,
        input_size: int = 640,
        confidence_threshold: float = 0.25,
        iou_threshold: float = 0.45,
        session: Any | None = None,
    ) -> None:
        self.model_path = model_path
        self.providers = providers or ["CPUExecutionProvider"]
        self.input_size = input_size
        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold
        self._session = session

    def _get_session(self) -> Any:
        if self._session is None:
            if self.model_path is None:
                raise ValueError("model_path must be set when no session is injected")
            self._session = ort.InferenceSession(
                str(self.model_path), providers=self.providers
            )
        return self._session

    def detect(self, image: Image.Image) -> list[DetectedBox]:
        session = self._get_session()
        inp_tensor, scale, (pad_x, pad_y) = _letterbox(image, self.input_size)
        input_name = session.get_inputs()[0].name
        outputs = session.run(None, {input_name: inp_tensor})
        raw = np.asarray(outputs[0])
        if raw.ndim == 3:
            raw = raw[0]  # (C, N) or (N, C)
        if raw.ndim != 2:
            return []

        # Standard YOLOv8 ONNX output is (4 + num_classes, num_anchors)
        if (raw.shape[0] < raw.shape[1] and raw.shape[0] >= 5) or (
            raw.shape[1] < 5 and raw.shape[0] >= 5
        ):
            preds = raw.T  # (N, 4 + C)
        else:
            preds = raw  # already (N, 4 + C)

        if preds.shape[1] < 5:
            return []

        xywh = preds[:, :4]
        class_scores = preds[:, 4:]
        class_ids = np.argmax(class_scores, axis=1)
        scores = np.max(class_scores, axis=1)

        mask = scores >= self.confidence_threshold
        if not np.any(mask):
            return []

        xywh = xywh[mask]
        scores = scores[mask]
        class_ids = class_ids[mask]

        cx, cy, w, h = xywh[:, 0], xywh[:, 1], xywh[:, 2], xywh[:, 3]
        x1 = (cx - w / 2.0 - pad_x) / scale
        y1 = (cy - h / 2.0 - pad_y) / scale
        x2 = (cx + w / 2.0 - pad_x) / scale
        y2 = (cy + h / 2.0 - pad_y) / scale

        orig_w, orig_h = image.size
        boxes = np.stack(
            [
                np.clip(x1, 0, orig_w),
                np.clip(y1, 0, orig_h),
                np.clip(x2, 0, orig_w),
                np.clip(y2, 0, orig_h),
            ],
            axis=1,
        )

        keep = _nms(boxes, scores, self.iou_threshold)
        results: list[DetectedBox] = []
        for idx in keep:
            bx1, by1, bx2, by2 = boxes[idx]
            if bx2 - bx1 < 2 or by2 - by1 < 2:
                continue
            results.append(
                DetectedBox(
                    x1=int(round(bx1)),
                    y1=int(round(by1)),
                    x2=int(round(bx2)),
                    y2=int(round(by2)),
                    confidence=float(scores[idx]),
                    class_id=int(class_ids[idx]),
                )
            )
        return results
