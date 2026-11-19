"""
Scraper — site navigation and meme extraction (Blocks 3–4).

Architecture supports authenticated, anonymous, and future upload flows.
"""

from modules.scraper.base import BasePlatformScraper
from modules.scraper.context import ScrapeContext, ScraperPurpose
from modules.scraper.jebzdzidy import JebzdzidyScraper
from modules.scraper.ninegag import NineGagScraper
from modules.scraper.session_mode import BrowserSessionMode

__all__ = [
    "BasePlatformScraper",
    "BrowserSessionMode",
    "JebzdzidyScraper",
    "NineGagScraper",
    "ScrapeContext",
    "ScraperPurpose",
]
