from __future__ import annotations

FEED_URLS: dict[str, str] = {
    "top_weekly": "https://9gag.com/trending",
    "trending": "https://9gag.com/trending",
    "hot": "https://9gag.com/hot",
}

FEED_POST_ROOT_SELECTORS: tuple[str, ...] = (
    "article[data-entry-id]",
    "div[data-entry-id]",
    "article",
    "article.post",
    "div.post",
)

POST_ID_ATTR = "data-entry-id"
POST_LINK_SELECTORS: tuple[str, ...] = (
    "a[href*='/gag/']",
    "a.post-title",
    "a[data-entry-id]",
)
POST_TITLE_SELECTORS: tuple[str, ...] = ("h2", "h1", ".post-title", "a.post-title")
POST_UPVOTE_SELECTORS: tuple[str, ...] = (
    "[data-testid='post-upvotes']",
    ".post-upvotes",
    ".upvote",
    ".points",
    "[data-testid='upvote']",
    ".gag-stats .upvote",
    ".gag-votes",
)
POST_COMMENT_SELECTORS: tuple[str, ...] = (
    "[data-testid='post-comments']",
    ".post-comments",
    ".comment",
    ".comment-count",
    "[data-testid='comment']",
    ".gag-stats .comment",
    ".gag-comments",
)
POST_AUTHOR_SELECTORS: tuple[str, ...] = (
    "[data-testid='post-author']",
    ".post-author a",
    "a.username",
    ".author",
    ".gag-user",
    ".user-name",
)
POST_INTEREST_SELECTORS: tuple[str, ...] = ("a[href*='/interest/']",)
POST_TAG_SELECTORS: tuple[str, ...] = (".tag", "a.tag", ".post-tags a")
POST_MEDIA_IMAGE_SELECTORS: tuple[str, ...] = (
    "img.post-image",
    "img[src*='9gag']",
    "picture img",
    "img[loading='lazy']",
)
POST_MEDIA_VIDEO_SELECTORS: tuple[str, ...] = ("video source", "video[src]")

POST_BY_ID_TEMPLATE = "#jsid-post-{post_id}"

FEED_SCROLL_JS = "window.scrollBy(0, arguments[0]);"
