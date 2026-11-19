"""
Platform capability flags for scrapers and future uploaders.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PlatformCapabilities:
    """Describes what a platform supports (V1 registry)."""

    platform_id: str
    display_name: str
    supports_upload: bool
    supports_video: bool
    supports_comments: bool
    supports_tags: bool
    requires_login: bool
    supports_anonymous_scrape: bool
