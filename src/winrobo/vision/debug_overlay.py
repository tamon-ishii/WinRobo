"""Visual debug overlay generator for failed or inspected ONNX vision lookups."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Sequence

from PIL import Image, ImageDraw

from winrobo.config.settings import default_data_dir
from winrobo.vision.pipeline import VisualElement


def render_debug_overlay(
    image: Image.Image,
    elements: Sequence[VisualElement],
    *,
    offset: tuple[int, int] = (0, 0),
    query: str = "",
) -> Image.Image:
    """Draw detected OCR/YOLO bounding boxes and labels onto a copy of `image`."""
    annotated = image.convert("RGB").copy()
    draw = ImageDraw.Draw(annotated)
    ox, oy = offset

    color_map = {
        "ocr": (46, 204, 113),          # green
        "icon_caption": (52, 152, 219), # blue
        "icon_box": (230, 126, 34),     # orange
    }

    if query:
        draw.rectangle([0, 0, min(annotated.width, 520), 22], fill=(20, 20, 30))
        draw.text((6, 4), f"Query: {query} | Detected: {len(elements)}", fill=(255, 255, 100))

    for elem in elements:
        x1, y1, x2, y2 = elem.bbox
        lx1, ly1, lx2, ly2 = x1 - ox, y1 - oy, x2 - ox, y2 - oy
        color = color_map.get(elem.source, (231, 76, 60))
        draw.rectangle([lx1, ly1, lx2, ly2], outline=color, width=2)
        tag = f"{elem.source}:{elem.label[:28]} ({elem.confidence:.2f})"
        ty = max(0, ly1 - 14)
        draw.rectangle([lx1, ty, min(annotated.width, lx1 + len(tag) * 6 + 6), ty + 14], fill=color)
        draw.text((lx1 + 3, ty + 1), tag, fill=(255, 255, 255))

    return annotated


def save_debug_capture(
    image: Image.Image,
    elements: Sequence[VisualElement],
    *,
    offset: tuple[int, int] = (0, 0),
    query: str = "",
    output_dir: Path | None = None,
) -> Path:
    """Render and save a timestamped debug PNG into `<data_dir>/debug_captures/`."""
    out_dir = output_dir or (default_data_dir() / "debug_captures")
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    safe_q = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in query)[:24] or "capture"
    path = out_dir / f"{ts}_{safe_q}.png"
    annotated = render_debug_overlay(image, elements, offset=offset, query=query)
    annotated.save(path, format="PNG")
    return path
