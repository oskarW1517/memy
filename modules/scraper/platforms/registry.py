"""
Platform capability registry.
"""

from __future__ import annotations

from modules.scraper.platforms.capabilities import PlatformCapabilities

NINEGAG = PlatformCapabilities(
    platform_id="9gag",
    display_name="9gag",
    supports_upload=False,
    supports_video=True,
    supports_comments=True,
    supports_tags=True,
    requires_login=False,
    supports_anonymous_scrape=True,
)

JEBZDZIDY = PlatformCapabilities(
    platform_id="jebzdzidy",
    display_name="jebzdzidy.pl",
    supports_upload=False,
    supports_video=True,
    supports_comments=False,
    supports_tags=False,
    requires_login=False,
    supports_anonymous_scrape=True,
)

_REGISTRY: dict[str, PlatformCapabilities] = {
    NINEGAG.platform_id: NINEGAG,
    JEBZDZIDY.platform_id: JEBZDZIDY,
}


def get_platform_capabilities(platform_id: str) -> PlatformCapabilities:
    try:
        return _REGISTRY[platform_id]
    except KeyError as exc:
        raise KeyError(f"Unknown platform: {platform_id!r}") from exc


def list_platforms() -> list[PlatformCapabilities]:
    return list(_REGISTRY.values())
