from __future__ import annotations

import enum

class PipelineStage(enum.StrEnum):

    SCRAPED = "scraped"
    SANITIZED = "sanitized"
    OCR_COMPLETE = "ocr_complete"
    EMBEDDING_QUEUED = "embedding_queued"
    EMBEDDING_READY = "embedding_ready"

EMBEDDING_ENQUEUE_PREREQUISITES = frozenset({PipelineStage.OCR_COMPLETE})
