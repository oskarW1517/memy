"""Image embedding for the Meme Engine (Block 7)."""

from modules.embeddings.clip import (
    CLIP_MODEL_NAME,
    EMBEDDING_DIMENSIONS,
    ClipImageEmbedder,
    EmbeddingError,
)

__all__ = [
    "CLIP_MODEL_NAME",
    "EMBEDDING_DIMENSIONS",
    "ClipImageEmbedder",
    "EmbeddingError",
]
