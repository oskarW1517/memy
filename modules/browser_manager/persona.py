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
    return f"--user-data-dir={chrome_user_data_dir(persona_id, mode)}"
