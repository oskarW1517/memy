from __future__ import annotations

CANONICAL_ORIGIN = "https://jbzd.com.pl"

FEED_URLS: dict[str, str] = {
    "top_weekly": f"{CANONICAL_ORIGIN}/",
    "trending": f"{CANONICAL_ORIGIN}/gorace",
    "hot": f"{CANONICAL_ORIGIN}/gorace",
    "home": f"{CANONICAL_ORIGIN}/",
}

FEED_ARTICLE_SELECTORS: tuple[str, ...] = ("article",)
FEED_POST_LINK_SELECTORS: tuple[str, ...] = (
    "a[href*='/obr/']",
    "h2 a",
    "a.post-link",
)
FEED_EXPAND_SELECTORS: tuple[str, ...] = (
    "a[href*='rozwin']",
    "button.expand",
    "[data-action='expand']",
)
FEED_COLLAPSED_TEXT_MARKERS: tuple[str, ...] = (
    "obrazek zwinięty",
    "kliknij aby rozwinąć",
    "kliknij aby rozwinac",
)
FEED_LOGIN_WALL_MARKERS: tuple[str, ...] = (
    "zaloguj się aby zobaczyć",
    "zaloguj sie aby zobaczyc",
)

POST_PAGE_MEDIA_IMAGE_SELECTORS: tuple[str, ...] = (
    "img[src*='jbzd.com.pl/contents']",
    "img[src*='i1.jbzd.com.pl']",
    "img[src*='i2.jbzd.com.pl']",
    ".post-content img",
    "article img",
)
POST_PAGE_VIDEO_SELECTORS: tuple[str, ...] = (
    "video[src]",
    "video source",
    ".plyr video",
)
POST_TITLE_SELECTORS: tuple[str, ...] = ("h1", "h2", ".post-title")
POST_AUTHOR_SELECTORS: tuple[str, ...] = (
    ".article-info a[href*='/uzytkownik/']",
    ".article-info a[href*='/profil/']",
    "a[href*='uzytkownik']",
    "[class*='author'] a",
)
POST_TIME_SELECTORS: tuple[str, ...] = (
    "span.article-time[data-date]",
    "span.article-time",
)
POST_CATEGORY_SELECTORS: tuple[str, ...] = (
    "a.article-category-parent",
    "a.article-category",
)
POST_TAG_SELECTORS: tuple[str, ...] = ("a[href*='/tag/']", ".tag a")
POST_PLUS_SELECTORS: tuple[str, ...] = (
    "span.article-actions-info.plus-type",
    "span.plus-type",
)
POST_COMMENT_SELECTORS: tuple[str, ...] = (
    ".article-title-comments-count span",
    ".comment-count",
    "a[href*='#comments']",
)

IGNORE_MEDIA_PATH_MARKERS: tuple[str, ...] = (
    "/images/",
    "/fonts/",
    "sprites.png",
    "default.jpg",
    "coin.png",
    "favicon",
)
