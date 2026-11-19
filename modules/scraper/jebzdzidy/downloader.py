"""
JBZD media download — canonical resolution + validated stream download.
"""

from __future__ import annotations

from modules.scraper.media.resolution import MediaResolutionMetadata, ResolutionSource
from modules.scraper.media.resolver import download_resolved_media
from modules.scraper.media.stream_downloader import DownloadResult
from modules.scraper.jebzdzidy.media_resolver import JebzdzidyMediaResolver


def download_post_media(
    media_url: str,
    *,
    meme_id: str,
    platform: str = "jebzdzidy",
    resolution: MediaResolutionMetadata | None = None,
) -> tuple[DownloadResult, MediaResolutionMetadata]:
    resolved = resolution or JebzdzidyMediaResolver().resolve(
        original_url=media_url,
        source=ResolutionSource.POST_PAGE_DOM,
    )
    result = download_resolved_media(platform, meme_id, resolved)
    return result, resolved
