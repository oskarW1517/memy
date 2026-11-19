"""
Manual login session — human-in-the-loop cookie/bootstrap helper.

Opens headed Chrome on a persona profile so the operator can log in and/or
accept cookies manually. Cookies persist in the native Chrome user-data-dir,
so later scrapes reuse them (long-lived browser identities, PRD §3).
"""

from __future__ import annotations

from collections.abc import Callable

from modules.browser_manager.browser_session import BrowserSession
from modules.browser_manager.session_mode import BrowserSessionMode


def run_login_session(
    persona_id: str,
    mode: BrowserSessionMode,
    start_url: str,
    *,
    input_func: Callable[[str], str] = input,
) -> bool:
    """
    Open a headed Chrome session for ``persona_id`` at ``start_url``.

    The human logs in / accepts cookies in the browser window.
    Returns True when the operator finished ('done'), False on abort/EOF.
    """
    print(f"Opening {start_url} for persona '{persona_id}' ({mode.value})...")
    with BrowserSession(persona_id, mode) as driver:
        driver.get(start_url)
        print("Log in and/or accept cookies in the browser window.")
        while True:
            try:
                answer = input_func(
                    "Type 'done' when finished (or 'abort'): "
                ).strip().lower()
            except EOFError:
                print("No interactive terminal detected; closing session.")
                return False
            if answer in ("done", "d"):
                print(f"Session closed. Cookies are saved in the persona profile ({mode.value}).")
                return True
            if answer in ("abort", "a", "q", "quit"):
                print("Login session aborted. Cookies set so far remain in the profile.")
                return False