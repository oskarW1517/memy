"""
JBZD (jebzdzidy) DOM selectors — isolated from scraper logic.

Canonical origin: https://jbzd.com.pl (jebzdzidy.pl redirects here).
"""

from __future__ import annotations

CANONICAL_ORIGIN = "https://jbzd.com.pl"

# Feed URLs — V1 hard limits; top_weekly uses home until dedicated filter confirmed.
FEED_URLS: dict[str, str] = {
    "top_weekly": f"{CANONICAL_ORIGIN}/",
    "trending": f"{CANONICAL_ORIGIN}/gorace",
    "hot": f"{CANONICAL_ORIGIN}/gorace",
    "home": f"{CANONICAL_ORIGIN}/",
}

# Stage 1 — feed listing.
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

# Stage 2 — post page (/obr/{id}/{slug}).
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
    "a[href*='/profil/']",
    "a[href*='/uzytkownik/']",
    ".author a",
)
POST_TAG_SELECTORS: tuple[str, ...] = ("a[href*='/tag/']", ".tag a")
POST_PLUS_SELECTORS: tuple[str, ...] = (
    ".plus-count",
    ".points",
    "[data-plus]",
)
POST_COMMENT_SELECTORS: tuple[str, ...] = (
    ".comment-count",
    "a[href*='#comments']",
)

# Paths to ignore when resolving images (UI assets).
IGNORE_MEDIA_PATH_MARKERS: tuple[str, ...] = (
    "/images/",
    "/fonts/",
    "sprites.png",
    "default.jpg",
    "coin.png",
    "favicon",
)
