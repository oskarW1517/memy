"""
Meme processing pipeline stages (V1 architecture).

Required order for full ingestion (Blocks 3–7 implement each step):

1. scrape
2. sanitize
3. OCR
4. enqueue embedding task  — **no inline CLIP during scrape**
5. background embedding generation (worker / Block 7+)
"""

from __future__ import annotations

import enum


class PipelineStage(enum.StrEnum):
    """Persisted in ``meme_pipeline_state.stage``."""

    SCRAPED = "scraped"
    SANITIZED = "sanitized"
    OCR_COMPLETE = "ocr_complete"
    EMBEDDING_QUEUED = "embedding_queued"
    EMBEDDING_READY = "embedding_ready"


# Stage required before a new embedding task may be enqueued (after OCR).
EMBEDDING_ENQUEUE_PREREQUISITES = frozenset({PipelineStage.OCR_COMPLETE})
