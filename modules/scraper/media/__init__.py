"""Validated media download utilities."""

from modules.scraper.media.host_allowlist import (
    assert_allowed_media_host,
    is_allowed_media_host,
)
from modules.scraper.media.resolution import (
    CanonicalMediaUrls,
    MediaFidelityTier,
    MediaResolutionMetadata,
    ResolutionSource,
    SourceFidelityMetadata,
)
from modules.scraper.media.resolver import (
    build_minimal_resolution,
    download_resolved_media,
)
from modules.scraper.media.sanitizer import (
    SanitizeError,
    SanitizeResult,
    sanitize_file,
    sanitize_meme,
)
from modules.scraper.media.stream_downloader import DownloadResult, MediaDownloadError
from modules.scraper.media.validator import validate_media_chunk

__all__ = [
    "CanonicalMediaUrls",
    "DownloadResult",
    "MediaDownloadError",
    "MediaFidelityTier",
    "MediaResolutionMetadata",
    "ResolutionSource",
    "SanitizeError",
    "SanitizeResult",
    "SourceFidelityMetadata",
    "assert_allowed_media_host",
    "build_minimal_resolution",
    "download_resolved_media",
    "is_allowed_media_host",
    "sanitize_file",
    "sanitize_meme",
    "validate_media_chunk",
]
