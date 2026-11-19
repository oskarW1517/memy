"""
Selenium browser session lifecycle (context manager).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from modules.browser_manager.chrome_driver import create_chrome_driver
from modules.browser_manager.config import BrowserConfig, load_browser_config
from modules.browser_manager.humanize import apply_viewport, random_sleep
from modules.browser_manager.profile_lock import ensure_profile_unlocked
from modules.browser_manager.session_mode import BrowserSessionMode

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver


class BrowserSession:
    """
    Owns one WebDriver instance tied to a persona + browsing mode.

    Usage::

        with BrowserSession(persona_id, BrowserSessionMode.AUTHENTICATED) as driver:
            driver.get("https://example.com")
    """

    def __init__(
        self,
        persona_id: str,
        mode: BrowserSessionMode = BrowserSessionMode.AUTHENTICATED,
        *,
        config: BrowserConfig | None = None,
        check_profile_lock: bool = True,
        interactive_lock_prompt: bool = True,
    ) -> None:
        self.persona_id = persona_id
        self.mode = mode
        self.config = config or load_browser_config()
        self.check_profile_lock = check_profile_lock
        self.interactive_lock_prompt = interactive_lock_prompt
        self._driver: WebDriver | None = None

    def __enter__(self) -> WebDriver:
        if self.check_profile_lock:
            ensure_profile_unlocked(
                self.persona_id,
                self.mode,
                interactive=self.interactive_lock_prompt,
            )

        random_sleep(self.config)
        self._driver = create_chrome_driver(
            self.persona_id, self.mode, self.config
        )
        apply_viewport(self._driver, self.config)
        random_sleep(self.config)
        return self._driver

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._driver is not None:
            try:
                self._driver.quit()
            finally:
                self._driver = None

    @property
    def driver(self) -> WebDriver | None:
        return self._driver
