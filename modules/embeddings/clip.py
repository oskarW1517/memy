from __future__ import annotations

import logging
import os
from pathlib import Path

CLIP_MODEL_NAME = "openai/clip-vit-base-patch32"
EMBEDDING_DIMENSIONS = 512

_IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"})

_WEIGHT_SUFFIXES = (".safetensors", ".bin", ".pth", ".msgpack")

_OFFLINE_ENV = ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE")

logger = logging.getLogger(__name__)

def _offline_allowed() -> bool:
    raw = os.environ.get("MEME_ENGINE_HF_OFFLINE", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}

class EmbeddingError(RuntimeError):
    pass

def _first_frame_as_pil(video_path: Path):
    import cv2

    capture = cv2.VideoCapture(str(video_path))
    try:
        ok, frame = capture.read()
    finally:
        capture.release()
    if not ok or frame is None:
        raise EmbeddingError(
            f"could not read first video frame: {video_path.name}"
        )

    import numpy as np
    from PIL import Image

    rgb = np.ascontiguousarray(frame[:, :, ::-1])
    return Image.fromarray(rgb)

def hf_snapshot_dir(model_name: str = CLIP_MODEL_NAME) -> Path:
    from modules.utils.paths import huggingface_cache_dir

    slug = str(model_name).strip("/").replace("/", "--")
    return huggingface_cache_dir() / f"models--{slug}"

def hf_model_is_cached(model_name: str = CLIP_MODEL_NAME) -> bool:
    snapshots = hf_snapshot_dir(model_name) / "snapshots"
    if not snapshots.is_dir():
        return False
    for revision in snapshots.iterdir():
        if not revision.is_dir():
            continue
        for weight in revision.rglob("*"):
            try:
                if not weight.is_file():
                    continue
                if weight.suffix.lower() in _WEIGHT_SUFFIXES:
                    return True
            except OSError:
                continue
    return False

def configure_hf_offline(model_name: str = CLIP_MODEL_NAME) -> tuple[bool, tuple[str, ...]]:
    cached = hf_model_is_cached(model_name)

    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    if not (cached and _offline_allowed()):
        return cached, ()
    set_keys: list[str] = []
    for key in _OFFLINE_ENV:
        if key not in os.environ:
            os.environ[key] = "1"
            set_keys.append(key)
    return cached, tuple(set_keys)

class ClipImageEmbedder:

    def __init__(self, model_name: str = CLIP_MODEL_NAME) -> None:
        self._model_name = model_name
        self._model = None

    def _load_model(self):
        if self._model is None:
            cached, set_keys = configure_hf_offline(self._model_name)
            from sentence_transformers import (
                SentenceTransformer,
            )

            if cached:
                logger.info(
                    "CLIP model %s loaded from local cache; no Hub requests",
                    self._model_name,
                )
            else:
                logger.info(
                    "CLIP model %s not cached yet; one-time download allowed",
                    self._model_name,
                )
            try:
                self._model = SentenceTransformer(
                    self._model_name, local_files_only=cached
                )
            except Exception as exc:
                if not cached:
                    raise

                for key in set_keys:
                    os.environ.pop(key, None)
                logger.warning(
                    "offline load of %s failed (%s); retrying with downloads allowed",
                    self._model_name,
                    exc,
                )
                self._model = SentenceTransformer(
                    self._model_name, local_files_only=False
                )
        return self._model

    def embed_image(self, image_path: Path | str) -> list[float]:
        path = Path(image_path)
        if not path.is_file():
            raise EmbeddingError(f"media file not found: {path}")

        model = self._load_model()

        if path.suffix.lower() in _IMAGE_SUFFIXES:
            from PIL import Image

            image = Image.open(path).convert("RGB")
        else:
            image = _first_frame_as_pil(path)

        vectors = model.encode(
            [image], convert_to_tensor=True, normalize_embeddings=True
        )
        vector = [float(x) for x in vectors[0].tolist()]
        if len(vector) != EMBEDDING_DIMENSIONS:
            raise EmbeddingError(
                f"unexpected embedding dimension {len(vector)} "
                f"(expected {EMBEDDING_DIMENSIONS})"
            )
        return vector
