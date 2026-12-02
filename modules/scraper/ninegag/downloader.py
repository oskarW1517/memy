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
    post_id: str | None = None,
) -> tuple[DownloadResult, MediaResolutionMetadata]:
    resolved = resolution or NineGagMediaResolver().resolve(
        original_url=media_url, post_id=post_id
    )
    result = download_resolved_media(platform, meme_id, resolved)
    return result, resolved
