"""
Browser Manager — Selenium + persistent Chrome personas (Block 2).

Persistence: native Chrome ``--user-data-dir`` only (see ``persona.py``).
No cookie export/import or Selenium cookie injection layers.
"""

from modules.browser_manager.browser_manager import BrowserManager
from modules.browser_manager.browser_session import BrowserSession
from modules.browser_manager.profile_lock import ProfileLockError, ProfileLockReport
from modules.browser_manager.session_mode import BrowserSessionMode

__all__ = [
    "BrowserManager",
    "BrowserSession",
    "BrowserSessionMode",
    "ProfileLockError",
    "ProfileLockReport",
]
