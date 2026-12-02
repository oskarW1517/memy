from __future__ import annotations

import enum

class MediaFidelity(enum.StrEnum):

    THUMBNAIL = "thumbnail"
    PREVIEW = "preview"
    CANONICAL = "canonical"
    TRANSCODED = "transcoded"

class ResolutionSource(enum.StrEnum):

    FEED_DOM = "feed_dom"
    POST_PAGE = "post_page"
    API_ASSIST = "api_assist"
    EXPAND_CLICK = "expand_click"
    FALLBACK = "fallback"
