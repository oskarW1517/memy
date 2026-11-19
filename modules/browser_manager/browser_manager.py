"""
Facade for browser lifecycle, lock checks, and session creation.
"""

from __future__ import annotations

from modules.browser_manager.browser_session import BrowserSession
from modules.browser_manager.config import BrowserConfig, load_browser_config
from modules.browser_manager.profile_lock import (
    ProfileLockReport,
    ensure_profile_unlocked,
    scan_profile_locks,
)
from modules.browser_manager.session_mode import BrowserSessionMode


class BrowserManager:
    """
    Entry point for scrapers and future upload automation.

    Supports authenticated and anonymous persistent Chrome profiles.
    """

    def __init__(self, config: BrowserConfig | None = None) -> None:
        self.config = config or load_browser_config()

    def check_profile_lock(
        self,
        persona_id: str,
        mode: BrowserSessionMode = BrowserSessionMode.AUTHENTICATED,
    ) -> ProfileLockReport:
        return scan_profile_locks(persona_id, mode)

    def ensure_profile_ready(
        self,
        persona_id: str,
        mode: BrowserSessionMode = BrowserSessionMode.AUTHENTICATED,
        *,
        interactive: bool = True,
    ) -> ProfileLockReport:
        return ensure_profile_unlocked(
            persona_id, mode, interactive=interactive
        )

    def open_session(
        self,
        persona_id: str,
        mode: BrowserSessionMode = BrowserSessionMode.AUTHENTICATED,
        *,
        check_profile_lock: bool = True,
        interactive_lock_prompt: bool = True,
    ) -> BrowserSession:
        return BrowserSession(
            persona_id,
            mode,
            config=self.config,
            check_profile_lock=check_profile_lock,
            interactive_lock_prompt=interactive_lock_prompt,
        )
