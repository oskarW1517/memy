from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Iterator

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver

@dataclass(frozen=True)
class FeedPostRef:

    post_id: str
    permalink: str | None = None
    feed_card_html: str | None = None

@dataclass
class PostPageExtraction:

    post_id: str
    canonical_permalink: str
    media_url: str | None = None
    media_type: str | None = None
    title: str | None = None
    author_username: str | None = None
    likes_count: int | None = None
    comments_count: int | None = None
    posted_at: str | None = None
    categories: list[str] = field(default_factory=list)
    platform_tags: list[str] = field(default_factory=list)
    page_html: str | None = None
    expand_click_required: bool = False

class FeedDiscoveryStage(ABC):

    @abstractmethod
    def discover(self, driver: WebDriver) -> Iterator[FeedPostRef]:
        ...

class PostPageExtractionStage(ABC):

    @abstractmethod
    def extract(self, driver: WebDriver, ref: FeedPostRef) -> PostPageExtraction | None:
        ...

class TwoStagePlatformExtractor(ABC):

    platform: str

    @abstractmethod
    def feed_discovery(self) -> FeedDiscoveryStage:
        raise NotImplementedError

    @abstractmethod
    def post_page(self) -> PostPageExtractionStage:
        raise NotImplementedError
