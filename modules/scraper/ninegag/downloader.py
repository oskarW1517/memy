"""
9gag media download — canonical resolution + validated stream download.
"""

from __future__ import annotations

from modules.scraper.media.resolution import MediaResolutionMetadata
from modules.scraper.media.resolver import download_resolved_media
from modules.scraper.media.stream_downloader import DownloadResult
from modules.scraper.ninegag.media_resolver import NineGagMediaResolver


def download_post_media(
    media_url: str,
    *,
    meme_id: str,
    platform: str = "9gag",
    resolution: MediaResolutionMetadata | None = None,
) -> tuple[DownloadResult, MediaResolutionMetadata]:
    """
    Resolve canonical URL (never assume feed thumbnail) then download.
    """
    resolved = resolution or NineGagMediaResolver().resolve(original_url=media_url)
    result = download_resolved_media(platform, meme_id, resolved)
    return result, resolved
