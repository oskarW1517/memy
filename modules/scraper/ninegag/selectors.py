"""
9gag DOM selectors — isolated from scraper logic for DOM-change recovery.

Update only this module when the site layout changes.
"""

from __future__ import annotations

# Feed URLs (V1: trending / hot only, hard limits enforced in scraper).
FEED_URLS: dict[str, str] = {
    "top_weekly": "https://9gag.com/trending",
    "trending": "https://9gag.com/trending",
    "hot": "https://9gag.com/hot",
}

# Feed list — post card roots (tried in order).
FEED_POST_ROOT_SELECTORS: tuple[str, ...] = (
    "article[data-entry-id]",
    "div[data-entry-id]",
    # Current 9gag DOM (verified 2026-11): plain <article> cards, no data-entry-id.
    "article",
    "article.post",
    "div.post",
)

# Within a post card.
POST_ID_ATTR = "data-entry-id"
POST_LINK_SELECTORS: tuple[str, ...] = (
    "a[href*='/gag/']",
    "a.post-title",
    "a[data-entry-id]",
)
POST_TITLE_SELECTORS: tuple[str, ...] = ("h2", "h1", ".post-title", "a.post-title")
POST_UPVOTE_SELECTORS: tuple[str, ...] = (
    ".post-upvotes",
    "[data-testid='post-upvotes']",
    ".points",
)
POST_COMMENT_SELECTORS: tuple[str, ...] = (
    ".post-comments",
    "[data-testid='post-comments']",
    ".comment-count",
)
POST_AUTHOR_SELECTORS: tuple[str, ...] = (
    ".post-author a",
    "a.username",
    ".author",
)
POST_TAG_SELECTORS: tuple[str, ...] = (".tag", "a.tag", ".post-tags a")
POST_MEDIA_IMAGE_SELECTORS: tuple[str, ...] = (
    "img.post-image",
    "img[src*='9gag']",
    "picture img",
    "img[loading='lazy']",
)
POST_MEDIA_VIDEO_SELECTORS: tuple[str, ...] = ("video source", "video[src]")

# Re-find post by id after stale element. The <article> card root carries a
# stable id="jsid-post-<full slug>"; data-entry-id also appears on inner title/
# media links, so targeting the article id returns the whole card (with image).
POST_BY_ID_TEMPLATE = "#jsid-post-{post_id}"

# Scroll container (fallback to window).
FEED_SCROLL_JS = "window.scrollBy(0, arguments[0]);"
