from modules.browser_manager.profile_lock import ProfileLockError, ProfileLockReport
from modules.browser_manager.session_mode import BrowserSessionMode


def __getattr__(name):
    if name == "BrowserManager":
        import importlib
        return getattr(importlib.import_module("modules.browser_manager.browser_manager"), name)
    if name == "BrowserSession":
        import importlib
        return getattr(importlib.import_module("modules.browser_manager.browser_session"), name)
    raise AttributeError(f"module 'modules.browser_manager' has no attribute {name!r}")

__all__ = [
    "BrowserManager",
    "BrowserSession",
    "BrowserSessionMode",
    "ProfileLockError",
    "ProfileLockReport",
]
