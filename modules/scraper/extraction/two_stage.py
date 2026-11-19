"""
Two-stage extraction architecture for SSR-heavy platforms (e.g. JBZD).

Stage 1: feed discovery — collect post references from listing page.
Stage 2: post page extraction — canonical metadata/media from permalink (source of truth).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Iterator

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver


@dataclass(frozen=True)
class FeedPostRef:
    """Minimal reference from feed discovery — not full post data."""

    post_id: str
    permalink: str | None = None
    feed_card_html: str | None = None


@dataclass
class PostPageExtraction:
    """
    Canonical extraction result from post page (source of truth).

    Used for media URLs, metadata, comments count, tags, permalink.
    """

    post_id: str
    canonical_permalink: str
    media_url: str | None = None
    media_type: str | None = None
    title: str | None = None
    author_username: str | None = None
    likes_count: int | None = None
    comments_count: int | None = None
    platform_tags: list[str] = field(default_factory=list)
    page_html: str | None = None
    expand_click_required: bool = False


class FeedDiscoveryStage(ABC):
    """Stage 1 — discover posts from feed/listing without trusting card media URLs."""

    @abstractmethod
    def discover(self, driver: WebDriver) -> Iterator[FeedPostRef]:
        """Yield post references; caller handles scroll/dedupe."""


class PostPageExtractionStage(ABC):
    """Stage 2 — extract canonical data from individual post page."""

    @abstractmethod
    def extract(self, driver: WebDriver, ref: FeedPostRef) -> PostPageExtraction | None:
        """Navigate to or focus post page and return canonical extraction."""


class TwoStagePlatformExtractor(ABC):
    """
    Combined contract for SSR-heavy platforms.

    JBZD Block 4 will implement both stages; 9gag may use stage 1 DOM + API assist
    while optionally skipping stage 2 for simple cards.
    """

    platform: str

    @abstractmethod
    def feed_discovery(self) -> FeedDiscoveryStage:
        raise NotImplementedError

    @abstractmethod
    def post_page(self) -> PostPageExtractionStage:
        raise NotImplementedError
