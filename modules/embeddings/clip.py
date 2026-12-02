from __future__ import annotations

from pathlib import Path

CLIP_MODEL_NAME = "openai/clip-vit-base-patch32"
EMBEDDING_DIMENSIONS = 512

_IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"})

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

class ClipImageEmbedder:

    def __init__(self, model_name: str = CLIP_MODEL_NAME) -> None:
        self._model_name = model_name
        self._model = None

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import (
                SentenceTransformer,
            )

            self._model = SentenceTransformer(self._model_name)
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
