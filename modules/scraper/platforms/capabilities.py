from __future__ import annotations

from dataclasses import dataclass

@dataclass(frozen=True)
class PlatformCapabilities:

    platform_id: str
    display_name: str
    supports_upload: bool
    supports_video: bool
    supports_comments: bool
    supports_tags: bool
    requires_login: bool
    supports_anonymous_scrape: bool
