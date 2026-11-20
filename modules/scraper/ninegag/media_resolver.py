"""
9gag canonical media resolver (browser-first; URL heuristics only in pre-Block-4).

API-assisted enrichment hooks live in ``api_assist`` — not used for download-only API scraping.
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

_PHOTO_ID_RE = re.compile(r"/photo/([A-Za-z0-9]+)")
_THUMB_MARKERS = ("100x100", "thumbnail-facebook", "thumbnail")


class NineGagMediaResolver(BaseMediaResolver):
    platform = "9gag"

    def resolve(
        self,
        *,
        original_url: str,
        post_id: str | None = None,
        source: ResolutionSource = ResolutionSource.FEED_DOM,
    ) -> MediaResolutionMetadata:
        attempts = []
        tier = infer_fidelity_tier_from_url(original_url)

        thumbnail = original_url if self._is_thumbnail(original_url) else None
        preview: str | None = None
        canonical: str | None = None
        transcoded: str | None = None

        if tier == MediaFidelityTier.THUMBNAIL:
            self._attempt(
                attempts,
                original_url,
                MediaFidelityTier.THUMBNAIL,
                source,
                success=True,
                reason="feed thumbnail discovered",
            )
            upgraded = self._upgrade_9cache_url(original_url) or (
                self._canonical_from_post_id(post_id) if post_id else None
            )
            if upgraded and upgraded != original_url:
                preview = upgraded
                canonical = upgraded
                self._attempt(
                    attempts,
                    upgraded,
                    MediaFidelityTier.CANONICAL,
                    ResolutionSource.FALLBACK_HEURISTIC,
                    success=True,
                    reason="heuristic 9cache upgrade from thumbnail",
                )
        elif ".mp4" in original_url.lower() or ".webm" in original_url.lower():
            transcoded = original_url
            canonical = original_url
        else:
            canonical = original_url

        preferred = canonical or preview or transcoded or thumbnail or original_url
        preferred_tier = (
            MediaFidelityTier.TRANSCODED
            if transcoded
            else MediaFidelityTier.CANONICAL
            if canonical and canonical != thumbnail
            else tier
        )

        urls = CanonicalMediaUrls(
            thumbnail_url=thumbnail,
            preview_url=preview,
            canonical_url=canonical or transcoded,
            preferred_download_url=preferred,
        )
        return MediaResolutionMetadata.from_canonical(
            original_url,
            urls,
            resolution_source=source,
            quality_tier=preferred_tier,
            fallback_attempts=attempts,
        )

    def _is_thumbnail(self, url: str) -> bool:
        lower = url.lower()
        return any(m in lower for m in _THUMB_MARKERS)

    def _canonical_from_post_id(self, post_id: str) -> str | None:
        """Deterministic 9gag CDN photo URL from the gag id.

        The feed DOM only exposes ``thumbnail-facebook/..._100x100.jpg`` share
        icons; full-size assets follow the stable pattern
        ``img-9gag-fun.9cache.com/photo/{post_id}_460s.jpg`` (verified in
        feed snapshots, stage-notes/_diag_9gag_media.py).
        """
        if re.fullmatch(r"[A-Za-z0-9]+", post_id):
            return f"https://img-9gag-fun.9cache.com/photo/{post_id}_460s.jpg"
        return None

    def _upgrade_9cache_url(self, thumbnail_url: str) -> str | None:
        """
        Heuristic upgrade: thumbnail-facebook path → photo asset path.

        Full fidelity still requires browser/API assist in Block 4+.
        """
        match = _PHOTO_ID_RE.search(thumbnail_url)
        if match:
            photo_id = match.group(1)
            return f"https://img-9gag-fun.9cache.com/photo/{photo_id}.jpg"
        # thumbnail-facebook hashes may not include photo id — return None
        if "thumbnail-facebook" in thumbnail_url:
            return None
        return thumbnail_url.replace("100x100", "700b").replace("thumbnail", "photo")
