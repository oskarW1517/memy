"""
Media resolution protocols and shared download pipeline.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Protocol

from modules.scraper.media.host_allowlist import assert_allowed_media_host
from modules.scraper.media.resolution import (
    CanonicalMediaUrls,
    MediaFidelityTier,
    MediaResolutionAttempt,
    MediaResolutionMetadata,
    ResolutionSource,
)
from modules.scraper.media.stream_downloader import DownloadResult, stream_download_url
from modules.utils.paths import media_download_dir


class MediaResolver(Protocol):
    """Platform-specific canonical media resolver."""

    platform: str

    def resolve(
        self,
        *,
        original_url: str,
        post_id: str | None = None,
        source: ResolutionSource = ResolutionSource.FEED_DOM,
    ) -> MediaResolutionMetadata:
        """Map discovered feed URL to canonical download metadata."""


class BaseMediaResolver(ABC):
    """Helper base with fallback attempt logging."""

    platform: str

    def _attempt(
        self,
        attempts: list[MediaResolutionAttempt],
        url: str,
        tier: MediaFidelityTier,
        source: ResolutionSource,
        *,
        success: bool,
        reason: str | None = None,
    ) -> None:
        attempts.append(
            MediaResolutionAttempt(
                url=url,
                tier=tier,
                source=source,
                success=success,
                reason=reason,
            )
        )

    @abstractmethod
    def resolve(
        self,
        *,
        original_url: str,
        post_id: str | None = None,
        source: ResolutionSource = ResolutionSource.FEED_DOM,
    ) -> MediaResolutionMetadata:
        raise NotImplementedError


def download_resolved_media(
    platform: str,
    meme_id: str,
    resolution: MediaResolutionMetadata,
) -> DownloadResult:
    """
    Download using ``preferred_download_url`` after host allowlist check.

    Never downloads feed thumbnails unless explicitly selected as preferred.
    """
    url = resolution.preferred_download_url
    if not url:
        raise ValueError("No preferred_download_url in MediaResolutionMetadata")

    assert_allowed_media_host(platform, url)
    return stream_download_url(
        url,
        media_download_dir(platform),
        filename_stem=meme_id,
    )


def build_minimal_resolution(
    original_url: str,
    *,
    source: ResolutionSource = ResolutionSource.FEED_DOM,
) -> MediaResolutionMetadata:
    """
    Fallback when platform resolver not yet applied (backward compatibility).

    Block 4+ platform resolvers should replace this path.
    """
    from modules.scraper.media.resolution import infer_fidelity_tier_from_url

    tier = infer_fidelity_tier_from_url(original_url)
    urls = CanonicalMediaUrls(
        thumbnail_url=original_url if tier == MediaFidelityTier.THUMBNAIL else None,
        preview_url=original_url if tier == MediaFidelityTier.PREVIEW else None,
        canonical_url=original_url if tier == MediaFidelityTier.CANONICAL else None,
        preferred_download_url=original_url,
    )
    return MediaResolutionMetadata.from_canonical(
        original_url,
        urls,
        resolution_source=source,
        quality_tier=tier,
    )
