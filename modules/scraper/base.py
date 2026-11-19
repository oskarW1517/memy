"""
Abstract scraper contract (Blocks 3–4 implement platforms).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from modules.scraper.browser_gateway import ScraperBrowserGateway
from modules.scraper.context import ScrapeContext

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver


class BasePlatformScraper(ABC):
    """
    Platform scrapers receive a ``ScrapeContext`` and use the shared gateway.

    Subclasses implement navigation/extraction only; browser lifecycle stays
    in ``BrowserManager`` / ``BrowserSession``.
    """

    platform: str

    def __init__(
        self,
        gateway: ScraperBrowserGateway | None = None,
    ) -> None:
        self.gateway = gateway or ScraperBrowserGateway()

    @abstractmethod
    def run(self, context: ScrapeContext) -> None:
        """Execute a scrape/upload workflow for the given context."""

    def with_browser(self, context: ScrapeContext):
        """
        Context manager yielding a WebDriver for this scrape context.

        Example::

            with self.with_browser(context) as driver:
                driver.get(url)
        """
        return self.gateway.open(context)
