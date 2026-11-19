"""CLIP image embedding (Block 7, PRD Component E).

Vectors are unit-normalized 512-d floats stored in the ``meme_vectors``
vec0 table via :class:`modules.database.embedding_repository.EmbeddingRepository`.

Heavy dependencies (torch / sentence-transformers) are imported lazily so
that importing this module stays cheap for tests and CLI help.
"""

from __future__ import annotations

from pathlib import Path

CLIP_MODEL_NAME = "openai/clip-vit-base-patch32"
EMBEDDING_DIMENSIONS = 512

_IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"})


class EmbeddingError(RuntimeError):
    """Raised when an image (or video frame) cannot be embedded."""


def _first_frame_as_pil(video_path: Path):
    """Extract the first frame of a video as a PIL RGB image (OpenCV)."""
    import cv2  # opencv-python (requirements.txt)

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

    rgb = np.ascontiguousarray(frame[:, :, ::-1])  # BGR -> RGB
    return Image.fromarray(rgb)


class ClipImageEmbedder:
    """Lazy CLIP image encoder.

    The model is downloaded on first use (``~/.cache/huggingface``) and kept
    in memory for the process lifetime.
    """

    def __init__(self, model_name: str = CLIP_MODEL_NAME) -> None:
        self._model_name = model_name
        self._model = None

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import (  # lazy — pulls in torch
                SentenceTransformer,
            )

            self._model = SentenceTransformer(self._model_name)
        return self._model

    def embed_image(self, image_path: Path | str) -> list[float]:
        """Embed one image (or a video's first frame) into a unit vector.

        File existence is validated *before* the model loads so that missing
        media fails fast without a multi-hundred-MB model in memory.
        """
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
