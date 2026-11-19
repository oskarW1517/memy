"""
Per-platform media host allowlists.

Reject suspicious media hosts unless explicitly allowed.
"""

from __future__ import annotations

import fnmatch
from urllib.parse import urlparse

# Subdomain patterns — matched against netloc (lowercase).
PLATFORM_MEDIA_HOST_PATTERNS: dict[str, tuple[str, ...]] = {
    "9gag": (
        "*.9cache.com",
        "9cache.com",
        "img-9gag-fun.9cache.com",
        "miscmedia-9gag-fun.9cache.com",
    ),
    "jebzdzidy": (
        "*.jbzd.com.pl",
        "jbzd.com.pl",
        "i1.jbzd.com.pl",
        "i2.jbzd.com.pl",
    ),
}

# Aliases for platform ids used in config vs canonical host.
PLATFORM_ID_ALIASES: dict[str, str] = {
    "jbzd": "jebzdzidy",
}


def normalize_platform_id(platform: str) -> str:
    key = platform.strip().lower()
    return PLATFORM_ID_ALIASES.get(key, key)


def _host_matches_pattern(host: str, pattern: str) -> bool:
    host = host.lower()
    pattern = pattern.lower()
    if pattern.startswith("*."):
        suffix = pattern[1:]  # .9cache.com
        return host.endswith(suffix) or host == pattern[2:]
    return fnmatch.fnmatch(host, pattern) or host == pattern


def is_allowed_media_host(platform: str, url: str) -> bool:
    """Return True if ``url`` netloc is on the platform media allowlist."""
    platform_key = normalize_platform_id(platform)
    patterns = PLATFORM_MEDIA_HOST_PATTERNS.get(platform_key)
    if not patterns:
        return False

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    host = parsed.netloc.lower()
    if not host:
        return False

    return any(_host_matches_pattern(host, pattern) for pattern in patterns)


def assert_allowed_media_host(platform: str, url: str) -> None:
    if not is_allowed_media_host(platform, url):
        raise ValueError(
            f"Media host not allowlisted for {platform!r}: {urlparse(url).netloc}"
        )
