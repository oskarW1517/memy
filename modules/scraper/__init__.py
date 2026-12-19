from modules.scraper.context import ScrapeContext, ScraperPurpose
from modules.scraper.session_mode import BrowserSessionMode


def __getattr__(name):
    if name == "JebzdzidyScraper":
        import importlib
        return getattr(importlib.import_module("modules.scraper.jebzdzidy"), name)
    if name == "NineGagScraper":
        import importlib
        return getattr(importlib.import_module("modules.scraper.ninegag"), name)
    if name == "BasePlatformScraper":
        import importlib
        return getattr(importlib.import_module("modules.scraper.base"), name)
    raise AttributeError(f"module 'modules.scraper' has no attribute {name!r}")

__all__ = [
    "BasePlatformScraper",
    "BrowserSessionMode",
    "JebzdzidyScraper",
    "NineGagScraper",
    "ScrapeContext",
    "ScraperPurpose",
]
