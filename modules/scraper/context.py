"""
Scrape/upload context shared by all platform scrapers (Blocks 3+).
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

from modules.browser_manager.session_mode import BrowserSessionMode


class ScraperPurpose(enum.StrEnum):
    """Why the browser session is being opened."""

    SCRAPE = "scrape"
    UPLOAD = "upload"  # future V2 automation


@dataclass(frozen=True)
class ScrapeContext:
    """
    Immutable session descriptor passed into scrapers.

    Supports logged-in (authenticated) and logged-out (anonymous) scraping
    and future upload flows without API changes.
    """

    platform: str
    persona_id: str
    mode: BrowserSessionMode
    purpose: ScraperPurpose = ScraperPurpose.SCRAPE

    @property
    def is_authenticated(self) -> bool:
        return self.mode == BrowserSessionMode.AUTHENTICATED

    @property
    def is_anonymous(self) -> bool:
        return self.mode == BrowserSessionMode.ANONYMOUS
