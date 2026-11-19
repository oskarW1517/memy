"""
JBZD media URL resolution — small/ → normal/, host allowlist aware.
"""

from __future__ import annotations

import re

from modules.scraper.media.resolution import (
    CanonicalMediaUrls,
    MediaFidelityTier,
    MediaResolutionMetadata,
    ResolutionSource,
    infer_fidelity_tier_from_url,
)
from modules.scraper.media.resolver import BaseMediaResolver
from modules.scraper.jebzdzidy import selectors as S

_SMALL_TO_NORMAL = "/small/"
_NORMAL_SEGMENT = "/normal/"


class JebzdzidyMediaResolver(BaseMediaResolver):
    platform = "jebzdzidy"

    def resolve(
        self,
        *,
        original_url: str,
        post_id: str | None = None,
        source: ResolutionSource = ResolutionSource.POST_PAGE_DOM,
    ) -> MediaResolutionMetadata:
        attempts = []
        tier = infer_fidelity_tier_from_url(original_url)
        thumbnail: str | None = None
        preview: str | None = None
        canonical: str | None = None

        if _SMALL_TO_NORMAL in original_url.lower():
            thumbnail = original_url
            upgraded = original_url.replace(_SMALL_TO_NORMAL, _NORMAL_SEGMENT)
            upgraded = upgraded.replace("/small/", _NORMAL_SEGMENT)
            preview = upgraded
            canonical = upgraded
            self._attempt(
                attempts,
                original_url,
                MediaFidelityTier.THUMBNAIL,
                source,
                success=True,
                reason="feed small preview",
            )
            self._attempt(
                attempts,
                upgraded,
                MediaFidelityTier.CANONICAL,
                ResolutionSource.FALLBACK_HEURISTIC,
                success=True,
                reason="upgraded small→normal",
            )
        elif ".mp4" in original_url.lower() or ".webm" in original_url.lower():
            canonical = original_url
            tier = MediaFidelityTier.TRANSCODED
        else:
            canonical = original_url
            if tier == MediaFidelityTier.THUMBNAIL:
                thumbnail = original_url
            elif tier == MediaFidelityTier.PREVIEW:
                preview = original_url

        preferred = canonical or preview or thumbnail or original_url
        preferred_tier = (
            MediaFidelityTier.TRANSCODED
            if preferred and (".mp4" in preferred.lower() or ".webm" in preferred.lower())
            else MediaFidelityTier.CANONICAL
            if canonical
            else tier
        )

        urls = CanonicalMediaUrls(
            thumbnail_url=thumbnail,
            preview_url=preview,
            canonical_url=canonical,
            preferred_download_url=preferred,
        )
        return MediaResolutionMetadata.from_canonical(
            original_url,
            urls,
            resolution_source=source,
            quality_tier=preferred_tier,
            fallback_attempts=attempts,
        )


def is_jbzd_media_url(url: str) -> bool:
    """Return True if URL looks like JBZD meme media (not UI asset)."""
    lower = url.lower()
    if not any(host in lower for host in ("jbzd.com.pl",)):
        return False
    if any(marker in lower for marker in S.IGNORE_MEDIA_PATH_MARKERS):
        return False
    return "/contents/" in lower or lower.endswith((".mp4", ".webm", ".jpg", ".jpeg", ".png", ".gif", ".webp"))


def pick_best_media_url(candidates: list[str]) -> str | None:
    """Choose best URL from post-page candidates."""
    ranked: list[tuple[int, str]] = []
    for url in candidates:
        if not is_jbzd_media_url(url):
            continue
        score = 0
        lower = url.lower()
        if _NORMAL_SEGMENT in lower:
            score += 30
        if ".mp4" in lower or ".webm" in lower:
            score += 25
        if _SMALL_TO_NORMAL.replace("small", "small") in lower or "/small/" in lower:
            score += 10
        if "thumbnail" in lower:
            score += 1
        ranked.append((score, url))
    if not ranked:
        return None
    ranked.sort(key=lambda x: -x[0])
    return ranked[0][1]
