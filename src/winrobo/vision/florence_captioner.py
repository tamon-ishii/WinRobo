"""Florence-2 ONNX icon captioner for OmniParser v2."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import numpy as np
import onnxruntime as ort
from PIL import Image


class FlorenceOnnxCaptioner:
    """Runs Florence-2 ONNX vision-encoder + encoder-decoder captioning for icon crops."""

    IMAGE_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 3, 1, 1)
    IMAGE_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 3, 1, 1)

    def __init__(
        self,
        model_dir: Path | None = None,
        *,
        providers: list[str] | None = None,
        image_size: int = 384,
        max_new_tokens: int = 24,
        caption_fn: Callable[[Image.Image], str] | None = None,
    ) -> None:
        self.model_dir = Path(model_dir) if model_dir is not None else None
        self.providers = providers or ["CPUExecutionProvider"]
        self.image_size = image_size
        self.max_new_tokens = max_new_tokens
        self._caption_fn = caption_fn
        self._loaded = False
        self._tokenizer: Any = None
        self._vision_sess: Any = None
        self._embed_sess: Any = None
        self._encoder_sess: Any = None
        self._decoder_sess: Any = None

    def _find_onnx(self, stem: str) -> Path | None:
        if self.model_dir is None:
            return None
        for pattern in (
            f"onnx/{stem}.onnx",
            f"onnx/{stem}_fp16.onnx",
            f"onnx/{stem}_q4.onnx",
            f"{stem}.onnx",
        ):
            p = self.model_dir / pattern
            if p.is_file():
                return p
        return None

    def _ensure_loaded(self) -> None:
        if self._loaded or self._caption_fn is not None:
            return
        if self.model_dir is None:
            raise ValueError("model_dir must be set when no caption_fn is injected")

        from tokenizers import Tokenizer

        tok_path = self.model_dir / "tokenizer.json"
        self._tokenizer = Tokenizer.from_file(str(tok_path))

        vision_p = self._find_onnx("vision_encoder")
        embed_p = self._find_onnx("embed_tokens")
        enc_p = self._find_onnx("encoder_model")
        dec_p = self._find_onnx("decoder_model") or self._find_onnx("decoder_model_merged")
        if not all((vision_p, embed_p, enc_p, dec_p)):
            raise FileNotFoundError(
                f"Incomplete Florence-2 ONNX files in {self.model_dir}"
            )

        self._vision_sess = ort.InferenceSession(str(vision_p), providers=self.providers)
        self._embed_sess = ort.InferenceSession(str(embed_p), providers=self.providers)
        self._encoder_sess = ort.InferenceSession(str(enc_p), providers=self.providers)
        self._decoder_sess = ort.InferenceSession(str(dec_p), providers=self.providers)
        self._loaded = True

    def _preprocess_image(self, image: Image.Image) -> np.ndarray:
        resized = image.convert("RGB").resize(
            (self.image_size, self.image_size), Image.Resampling.BICUBIC
        )
        arr = np.asarray(resized, dtype=np.float32) / 255.0
        arr = np.transpose(arr, (2, 0, 1))[None, ...]
        return (arr - self.IMAGE_MEAN) / self.IMAGE_STD

    def caption(self, crop: Image.Image, prompt: str = "What is the function of this icon?") -> str:
        """Generate a short functional description for an icon crop."""
        if self._caption_fn is not None:
            return self._caption_fn(crop)

        self._ensure_loaded()
        pixel_values = self._preprocess_image(crop)
        vision_in = self._vision_sess.get_inputs()[0].name
        image_features = self._vision_sess.run(None, {vision_in: pixel_values})[0]

        enc = self._tokenizer.encode(prompt)
        input_ids = np.array([enc.ids], dtype=np.int64)
        embed_in = self._embed_sess.get_inputs()[0].name
        text_embeds = self._embed_sess.run(None, {embed_in: input_ids})[0]

        inputs_embeds = np.concatenate([image_features, text_embeds], axis=1)
        attention_mask = np.ones((1, inputs_embeds.shape[1]), dtype=np.int64)

        enc_inputs = {
            "inputs_embeds": inputs_embeds,
            "attention_mask": attention_mask,
        }
        encoder_hidden = self._encoder_sess.run(None, enc_inputs)[0]

        # BART/Florence-2 decoder start token id is typically 2 (</s>)
        bos_id = self._tokenizer.token_to_id("</s>")
        if bos_id is None:
            bos_id = 2
        eos_id = bos_id

        generated: list[int] = [bos_id]
        dec_input_names = {i.name for i in self._decoder_sess.get_inputs()}

        for _ in range(self.max_new_tokens):
            dec_ids = np.array([generated], dtype=np.int64)
            dec_embeds = self._embed_sess.run(None, {embed_in: dec_ids})[0]
            feed: dict[str, Any] = {
                "encoder_hidden_states": encoder_hidden,
                "encoder_attention_mask": attention_mask,
            }
            if "inputs_embeds" in dec_input_names:
                feed["inputs_embeds"] = dec_embeds
            elif "input_ids" in dec_input_names:
                feed["input_ids"] = dec_ids
            if "use_cache_branch" in dec_input_names:
                feed["use_cache_branch"] = np.array([False], dtype=np.bool_)

            logits = self._decoder_sess.run(None, feed)[0]
            next_token = int(np.argmax(logits[0, -1, :]))
            if next_token == eos_id and len(generated) > 1:
                break
            generated.append(next_token)

        decoded = self._tokenizer.decode(generated[1:], skip_special_tokens=True)
        return decoded.strip()
