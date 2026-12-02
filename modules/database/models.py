from __future__ import annotations

from dataclasses import dataclass
from typing import Any

@dataclass
class MemeRecord:

    meme_id: str
    source_platform: str | None = None
    source_url: str | None = None
    original_post_id: str | None = None
    download_timestamp: str | None = None
    post_timestamp: str | None = None
    local_file_path: str | None = None
    sanitized_file_path: str | None = None
    thumbnail_path: str | None = None
    media_type: str | None = None
    mime_type: str | None = None
    detected_language: str | None = None
    ocr_text: str | None = None
    caption_text: str | None = None
    author_username: str | None = None
    likes_count: int | None = None
    comments_count: int | None = None
    tags: str | None = None
    categories: str | None = None
    nsfw_flag: int | None = None
    duplicate_status: str = "unique"
    collection_id: str | None = None
    embedding_id: str | None = None
    upload_status: str | None = None
    human_review_required: int = 0

    def as_db_dict(self) -> dict[str, Any]:
        return {
            "meme_id": self.meme_id,
            "source_platform": self.source_platform,
            "source_url": self.source_url,
            "original_post_id": self.original_post_id,
            "download_timestamp": self.download_timestamp,
            "post_timestamp": self.post_timestamp,
            "local_file_path": self.local_file_path,
            "sanitized_file_path": self.sanitized_file_path,
            "thumbnail_path": self.thumbnail_path,
            "media_type": self.media_type,
            "mime_type": self.mime_type,
            "detected_language": self.detected_language,
            "ocr_text": self.ocr_text,
            "caption_text": self.caption_text,
            "author_username": self.author_username,
            "likes_count": self.likes_count,
            "comments_count": self.comments_count,
            "tags": self.tags,
            "categories": self.categories,
            "nsfw_flag": self.nsfw_flag,
            "duplicate_status": self.duplicate_status,
            "collection_id": self.collection_id,
            "embedding_id": self.embedding_id,
            "upload_status": self.upload_status,
            "human_review_required": self.human_review_required,
        }

@dataclass
class PipelineState:
    meme_id: str
    stage: str
    updated_at: str
    stage_updated_at: str
    failure_reason: str | None = None
    retryable: bool = True

@dataclass
class EmbeddingTask:
    task_id: str
    meme_id: str
    status: str
    priority: int
    created_at: str
    available_at: str
    started_at: str | None = None
    completed_at: str | None = None
    locked_at: str | None = None
    worker_id: str | None = None
    retry_count: int = 0
    attempt_count: int = 0
    max_attempts: int = 3
    last_error: str | None = None

@dataclass
class SimilarMeme:
    meme_id: str
    distance: float
