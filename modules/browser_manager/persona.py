"""
Browser persona paths for Selenium + Chrome.

Persistence model (required):
  options.add_argument(f"--user-data-dir={persona_path}")

Do NOT implement manual cookie export/import, Selenium cookie injection,
or custom cookie persistence layers. The Chrome profile is the persistence layer.
"""

from __future__ import annotations

from pathlib import Path

from modules.browser_manager.session_mode import BrowserSessionMode
from modules.utils.paths import get_project_root


def _persona_root(persona_id: str) -> Path:
    return get_project_root().joinpath("browser_profiles", persona_id)


def chrome_user_data_dir(
    persona_id: str,
    mode: BrowserSessionMode = BrowserSessionMode.AUTHENTICATED,
) -> Path:
    """
    Absolute ``--user-data-dir`` path (Windows-safe ``pathlib``).

    Authenticated and anonymous modes use **separate** native profiles so
    scrapers can run logged-in or logged-out without cookie manipulation.
    """
    if mode == BrowserSessionMode.AUTHENTICATED:
        subdir = "chrome-data"
    else:
        subdir = "chrome-data-anonymous"

    path = _persona_root(persona_id).joinpath(subdir)
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def chrome_user_data_arg(
    persona_id: str,
    mode: BrowserSessionMode = BrowserSessionMode.AUTHENTICATED,
) -> str:
    """Selenium-ready ``--user-data-dir=...`` argument."""
    return f"--user-data-dir={chrome_user_data_dir(persona_id, mode)}"
