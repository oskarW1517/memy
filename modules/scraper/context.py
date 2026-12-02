from __future__ import annotations

import enum
from dataclasses import dataclass

from modules.browser_manager.session_mode import BrowserSessionMode

class ScraperPurpose(enum.StrEnum):

    SCRAPE = "scrape"
    UPLOAD = "upload"

@dataclass(frozen=True)
class ScrapeContext:

    platform: str
    persona_id: str
    mode: BrowserSessionMode
    purpose: ScraperPurpose = ScraperPurpose.SCRAPE
    interactive: bool = True

    @property
    def is_authenticated(self) -> bool:
        return self.mode == BrowserSessionMode.AUTHENTICATED

    @property
    def is_anonymous(self) -> bool:
        return self.mode == BrowserSessionMode.ANONYMOUS

    @property
    def can_prompt_human(self) -> bool:
        return self.interactive
