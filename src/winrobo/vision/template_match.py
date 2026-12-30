"""Fast local image template matching using OpenCV (cv2.matchTemplate)."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from winrobo.vision.pipeline import VisualElement


def find_template(
    image: Image.Image,
    template: str | Path | Image.Image,
    *,
    threshold: float = 0.85,
    offset: tuple[int, int] = (0, 0),
) -> VisualElement | None:
    """Locate `template` inside `image` via normalized cross-correlation (TM_CCOEFF_NORMED)."""
    if isinstance(template, Image.Image):
        tpl_img = template.convert("RGB")
        label = "<template_image>"
    else:
        tpl_path = Path(template)
        if not tpl_path.is_file():
            raise FileNotFoundError(f"Template image not found: {tpl_path}")
        tpl_img = Image.open(tpl_path).convert("RGB")
        label = tpl_path.name

    hay_arr = np.asarray(image.convert("RGB"), dtype=np.uint8)
    tpl_arr = np.asarray(tpl_img, dtype=np.uint8)
    th, tw = tpl_arr.shape[:2]
    hh, hw = hay_arr.shape[:2]
    if th == 0 or tw == 0 or th > hh or tw > hw:
        return None

    res = cv2.matchTemplate(hay_arr, tpl_arr, cv2.TM_CCOEFF_NORMED)
    _min_val, max_val, _min_loc, max_loc = cv2.minMaxLoc(res)
    score = float(max_val)
    if score < float(threshold):
        return None

    ox, oy = offset
    x1 = int(max_loc[0]) + ox
    y1 = int(max_loc[1]) + oy
    return VisualElement(
        label=label,
        source="template",
        bbox=(x1, y1, x1 + tw, y1 + th),
        confidence=score,
    )
