from __future__ import annotations

from abc import ABC, abstractmethod

from modules.scraper.browser_gateway import ScraperBrowserGateway
from modules.scraper.context import ScrapeContext

class BasePlatformScraper(ABC):

    platform: str

    def __init__(
        self,
        gateway: ScraperBrowserGateway | None = None,
    ) -> None:
        self.gateway = gateway or ScraperBrowserGateway()

    @abstractmethod
    def run(self, context: ScrapeContext) -> None:
        ...

    def with_browser(self, context: ScrapeContext):
        return self.gateway.open(
            context, interactive_lock_prompt=context.interactive
        )
