"""
Canonical media resolution — thumbnail → preview → canonical → download URL.

The downloader must never assume feed thumbnails are the final media asset.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse


class MediaFidelityTier(enum.StrEnum):
    """Source fidelity tier for ranking and embedding quality (future)."""

    THUMBNAIL = "thumbnail"
    PREVIEW = "preview"
    CANONICAL = "canonical"
    TRANSCODED = "transcoded"


class ResolutionSource(enum.StrEnum):
    """Where the resolved URL came from."""

    FEED_DOM = "feed_dom"
    POST_PAGE_DOM = "post_page_dom"
    API_JSON = "api_json"
    BROWSER_FETCH = "browser_fetch"
    FALLBACK_HEURISTIC = "fallback_heuristic"


@dataclass
class MediaResolutionAttempt:
    """One fallback attempt during resolution."""

    url: str
    tier: MediaFidelityTier
    source: ResolutionSource
    success: bool
    reason: str | None = None


@dataclass
class CanonicalMediaUrls:
    """Resolved URL tiers before download."""

    thumbnail_url: str | None = None
    preview_url: str | None = None
    canonical_url: str | None = None
    preferred_download_url: str | None = None

    def best_available(self) -> str | None:
        """Highest-quality URL available for download."""
        for url in (
            self.preferred_download_url,
            self.canonical_url,
            self.preview_url,
            self.thumbnail_url,
        ):
            if url:
                return url
        return None


@dataclass
class MediaResolutionMetadata:
    """
    Full resolution trace for snapshots and future ranking.

    Tracks original discovery URL, canonical resolution, and fallbacks.
    """

    original_discovered_url: str
    thumbnail_url: str | None = None
    preview_url: str | None = None
    canonical_url: str | None = None
    preferred_download_url: str | None = None
    resolution_source: ResolutionSource | None = None
    quality_tier: MediaFidelityTier | None = None
    fallback_attempts: list[MediaResolutionAttempt] = field(default_factory=list)

    @classmethod
    def from_canonical(
        cls,
        original_discovered_url: str,
        urls: CanonicalMediaUrls,
        *,
        resolution_source: ResolutionSource,
        quality_tier: MediaFidelityTier,
        fallback_attempts: list[MediaResolutionAttempt] | None = None,
    ) -> MediaResolutionMetadata:
        preferred = urls.preferred_download_url or urls.best_available()
        return cls(
            original_discovered_url=original_discovered_url,
            thumbnail_url=urls.thumbnail_url,
            preview_url=urls.preview_url,
            canonical_url=urls.canonical_url,
            preferred_download_url=preferred,
            resolution_source=resolution_source,
            quality_tier=quality_tier,
            fallback_attempts=list(fallback_attempts or []),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_discovered_url": self.original_discovered_url,
            "thumbnail_url": self.thumbnail_url,
            "preview_url": self.preview_url,
            "canonical_url": self.canonical_url,
            "preferred_download_url": self.preferred_download_url,
            "resolution_source": (
                self.resolution_source.value if self.resolution_source else None
            ),
            "quality_tier": self.quality_tier.value if self.quality_tier else None,
            "fallback_attempts": [
                {
                    "url": a.url,
                    "tier": a.tier.value,
                    "source": a.source.value,
                    "success": a.success,
                    "reason": a.reason,
                }
                for a in self.fallback_attempts
            ],
        }


@dataclass
class SourceFidelityMetadata:
    """
    Source-side fidelity flags (not derived analyzer output).

    Future ranking / embedding quality may weight canonical > preview > thumbnail.
    """

    has_thumbnail: bool = False
    has_preview: bool = False
    has_canonical: bool = False
    has_transcoded: bool = False
    selected_tier: MediaFidelityTier | None = None

    @classmethod
    def from_resolution(cls, resolution: MediaResolutionMetadata) -> SourceFidelityMetadata:
        tier = resolution.quality_tier
        return cls(
            has_thumbnail=bool(resolution.thumbnail_url),
            has_preview=bool(resolution.preview_url),
            has_canonical=bool(resolution.canonical_url),
            has_transcoded=tier == MediaFidelityTier.TRANSCODED,
            selected_tier=tier,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "has_thumbnail": self.has_thumbnail,
            "has_preview": self.has_preview,
            "has_canonical": self.has_canonical,
            "has_transcoded": self.has_transcoded,
            "selected_tier": self.selected_tier.value if self.selected_tier else None,
        }


def infer_fidelity_tier_from_url(url: str) -> MediaFidelityTier:
    """Heuristic tier guess from URL path (platform-specific rules override in resolvers)."""
    lower = url.lower()
    if any(x in lower for x in ("100x100", "thumbnail", "thumb", "/small/")):
        return MediaFidelityTier.THUMBNAIL
    if any(x in lower for x in ("460sv", "preview", "/normal/", "_preview")):
        return MediaFidelityTier.PREVIEW
    if any(x in lower for x in (".mp4", ".webm", "transcode", "_460")):
        return MediaFidelityTier.TRANSCODED
    return MediaFidelityTier.CANONICAL
