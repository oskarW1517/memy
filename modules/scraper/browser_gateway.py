"""
Bridge between scraper layer and ``BrowserManager``.
"""

from __future__ import annotations

from modules.browser_manager.browser_manager import BrowserManager
from modules.browser_manager.browser_session import BrowserSession
from modules.scraper.context import ScrapeContext


class ScraperBrowserGateway:
    """Opens browser sessions for a ``ScrapeContext`` (scrape or future upload)."""

    def __init__(self, browser_manager: BrowserManager | None = None) -> None:
        self._manager = browser_manager or BrowserManager()

    def open(self, context: ScrapeContext, **session_kwargs) -> BrowserSession:
        return self._manager.open_session(
            context.persona_id,
            context.mode,
            **session_kwargs,
        )

    def check_lock(self, context: ScrapeContext):
        return self._manager.check_profile_lock(context.persona_id, context.mode)
