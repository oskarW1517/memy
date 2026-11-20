"""Analyzer — OCR, language detection, NSFW tagging, embeddings (Blocks 5–7)."""

from modules.analyzer.nsfw import (
    NsfwResult,
    apply_nsfw,
    classify_meme,
    classify_text,
    human_result,
    read_nsfw_source,
    write_nsfw_to_derived,
)

__all__ = [
    "NsfwResult",
    "apply_nsfw",
    "classify_meme",
    "classify_text",
    "human_result",
    "read_nsfw_source",
    "write_nsfw_to_derived",
]

