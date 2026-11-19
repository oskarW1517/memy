"""
JBZD feed iteration — incremental scroll, dedupe, stale-safe rediscovery.
"""

from __future__ import annotations

import random
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from modules.browser_manager.humanize import idle_pause, random_sleep, smooth_scroll
from modules.scraper.extraction.two_stage import FeedPostRef
from modules.scraper.jebzdzidy.extractors import discover_feed_posts

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver


@dataclass
class JebzdzidyFeedState:
    seen_post_ids: set[str] = field(default_factory=set)
    collected: int = 0
    scroll_rounds: int = 0


class JebzdzidyFeedIterator:
    """
    Yields ``FeedPostRef`` from live feed DOM (stage 1 only).

    Re-queries DOM each round — does not cache WebElements.
    """

    def __init__(
        self,
        driver: WebDriver,
        *,
        limit: int,
        max_scroll_rounds: int = 25,
        already_known: set[str] | None = None,
    ) -> None:
        self._driver = driver
        self._limit = limit
        self._max_scroll_rounds = max_scroll_rounds
        self._state = JebzdzidyFeedState(
            seen_post_ids=set(already_known or ()),
        )

    @property
    def state(self) -> JebzdzidyFeedState:
        return self._state

    def __iter__(self) -> Iterator[FeedPostRef]:
        stagnant_rounds = 0

        while self._state.collected < self._limit:
            if self._state.scroll_rounds >= self._max_scroll_rounds:
                break

            batch = discover_feed_posts(self._driver)
            new_in_batch = 0

            for ref in batch:
                if ref.post_id in self._state.seen_post_ids:
                    continue
                self._state.seen_post_ids.add(ref.post_id)
                self._state.collected += 1
                new_in_batch += 1
                yield ref

                if self._state.collected >= self._limit:
                    return

            self._state.scroll_rounds += 1

            if new_in_batch == 0:
                stagnant_rounds += 1
                if stagnant_rounds >= 4:
                    break
            else:
                stagnant_rounds = 0

            random_sleep()
            smooth_scroll(self._driver, direction="down", steps=random.randint(2, 4))
            if random.random() < 0.15:
                idle_pause()
