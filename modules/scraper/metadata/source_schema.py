"""
Source metadata — captured at scrape time from the platform.

Do NOT mix with derived fields (OCR, NSFW, language, embeddings).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class SourceMetadata:
    """Normalized platform-origin fields only."""

    meme_id: str
    platform: str
    source_url: str
    original_post_id: str
    media_url: str
    media_type: str
    scrape_mode: str
    scraped_at: str
    author_username: str | None = None
    likes_count: int | None = None
    comments_count: int | None = None
    post_timestamp: str | None = None
    caption_text: str | None = None
    platform_tags: list[str] = field(default_factory=list)
    local_file_path: str | None = None
    mime_type: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def write_json(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
