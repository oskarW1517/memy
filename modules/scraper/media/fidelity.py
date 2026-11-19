"""
Media fidelity tiers for source metadata and future ranking/embedding.
"""

from __future__ import annotations

import enum


class MediaFidelity(enum.StrEnum):
    """Quality tier of the resolved media asset."""

    THUMBNAIL = "thumbnail"
    PREVIEW = "preview"
    CANONICAL = "canonical"
    TRANSCODED = "transcoded"


class ResolutionSource(enum.StrEnum):
    """Where the preferred download URL was resolved from."""

    FEED_DOM = "feed_dom"
    POST_PAGE = "post_page"
    API_ASSIST = "api_assist"
    EXPAND_CLICK = "expand_click"
    FALLBACK = "fallback"
