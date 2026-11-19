"""
9gag feed iteration — incremental scroll, dedupe, stale-safe discovery.
"""

from __future__ import annotations

import random
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from modules.browser_manager.humanize import idle_pause, random_sleep, smooth_scroll
from modules.scraper.ninegag.extractors import RawFeedItem, discover_feed_items

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver


@dataclass
class FeedScrapeState:
    """Tracks seen posts for incremental feed scraping."""

    seen_post_ids: set[str] = field(default_factory=set)
    collected: int = 0
    scroll_rounds: int = 0


class NineGagFeedIterator:
    """
    Yields new ``post_id`` values from a live feed.

    Does NOT snapshot elements — consumers re-query DOM per post_id.
    """

    def __init__(
        self,
        driver: WebDriver,
        *,
        limit: int,
        max_scroll_rounds: int = 40,
        already_known: set[str] | None = None,
    ) -> None:
        self._driver = driver
        self._limit = limit
        self._max_scroll_rounds = max_scroll_rounds
        self._state = FeedScrapeState(
            seen_post_ids=set(already_known or ()),
        )

    @property
    def state(self) -> FeedScrapeState:
        return self._state

    def __iter__(self) -> Iterator[str]:
        stagnant_rounds = 0

        while self._state.collected < self._limit:
            if self._state.scroll_rounds >= self._max_scroll_rounds:
                break

            batch = discover_feed_items(self._driver)
            new_in_batch = 0

            for item in batch:
                if item.post_id in self._state.seen_post_ids:
                    continue
                self._state.seen_post_ids.add(item.post_id)
                self._state.collected += 1
                new_in_batch += 1
                yield item.post_id

                if self._state.collected >= self._limit:
                    return

            self._state.scroll_rounds += 1

            if new_in_batch == 0:
                stagnant_rounds += 1
                if stagnant_rounds >= 5:
                    break
            else:
                stagnant_rounds = 0

            random_sleep()
            smooth_scroll(self._driver, direction="down", steps=random.randint(2, 4))
            if random.random() < 0.2:
                idle_pause()
