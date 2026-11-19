"""
Normalize raw 9gag extractions into ``SourceMetadata``.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone

from modules.scraper.metadata.source_schema import SourceMetadata
from modules.scraper.ninegag.extractors import RawPostData

_SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def build_meme_id(platform: str, post_id: str) -> str:
    """Stable meme id from platform + post id."""
    slug = _SLUG_RE.sub("_", post_id).strip("_")[:80]
    return f"{platform}_{slug}"


def normalize_post(
    raw: RawPostData,
    *,
    scrape_mode: str,
    local_file_path: str | None = None,
    mime_type: str | None = None,
    media_url: str | None = None,
) -> SourceMetadata:
    meme_id = build_meme_id("9gag", raw.post_id)
    return SourceMetadata(
        meme_id=meme_id,
        platform="9gag",
        source_url=raw.source_url,
        original_post_id=raw.post_id,
        media_url=media_url or raw.media_url,
        media_type=raw.media_type,
        scrape_mode=scrape_mode,
        scraped_at=_utc_now(),
        author_username=raw.author_username,
        likes_count=raw.likes_count,
        comments_count=raw.comments_count,
        caption_text=raw.title,
        platform_tags=list(raw.platform_tags),
        local_file_path=local_file_path,
        mime_type=mime_type,
    )


def content_hash(path: str) -> str:
    """Optional fingerprint helper for dedupe extensions."""
    return hashlib.sha256(path.encode("utf-8")).hexdigest()[:16]
