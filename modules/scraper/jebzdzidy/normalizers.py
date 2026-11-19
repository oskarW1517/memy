"""
Normalize JBZD post-page extractions into ``SourceMetadata``.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from modules.scraper.extraction.two_stage import PostPageExtraction
from modules.scraper.metadata.source_schema import SourceMetadata

_SLUG_RE = re.compile(r"[^a-zA-Z0-9_-]+")


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def build_meme_id(post_id: str) -> str:
    slug = _SLUG_RE.sub("_", post_id).strip("_")[:80]
    return f"jebzdzidy_{slug}"


def normalize_post(
    extracted: PostPageExtraction,
    *,
    scrape_mode: str,
    discovered_media_url: str | None = None,
    local_file_path: str | None = None,
    mime_type: str | None = None,
    media_url: str | None = None,
) -> SourceMetadata:
    """Map stage-2 extraction to source-only metadata."""
    final_media = media_url or extracted.media_url or discovered_media_url or ""
    return SourceMetadata(
        meme_id=build_meme_id(extracted.post_id),
        platform="jebzdzidy",
        source_url=extracted.canonical_permalink,
        original_post_id=extracted.post_id,
        media_url=final_media,
        media_type=extracted.media_type or "image",
        scrape_mode=scrape_mode,
        scraped_at=_utc_now(),
        author_username=extracted.author_username,
        likes_count=extracted.likes_count,
        comments_count=extracted.comments_count,
        caption_text=extracted.title,
        platform_tags=list(extracted.platform_tags),
        local_file_path=local_file_path,
        mime_type=mime_type,
    )
