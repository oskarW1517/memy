"""
Browser manager configuration (``.env`` / environment).
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from modules.database.config import _load_dotenv_file


@dataclass(frozen=True)
class BrowserConfig:
    """V1 browser settings — headed Chrome only."""

    headed: bool
    page_load_timeout_sec: int
    script_timeout_sec: int
    sleep_min_sec: float
    sleep_max_sec: float
    idle_pause_min_sec: float
    idle_pause_max_sec: float
    scroll_step_min_px: int
    scroll_step_max_px: int
    scroll_pause_min_sec: float
    scroll_pause_max_sec: float
    viewport_presets: tuple[tuple[int, int], ...]


DEFAULT_VIEWPORTS: tuple[tuple[int, int], ...] = (
    (1366, 768),
    (1440, 900),
    (1536, 864),
    (1920, 1080),
)


def load_browser_config() -> BrowserConfig:
    _load_dotenv_file()
    headed_raw = os.environ.get("MEME_ENGINE_BROWSER_HEADED", "true").strip().lower()
    headed = headed_raw in ("1", "true", "yes", "on")

    return BrowserConfig(
        headed=headed,
        page_load_timeout_sec=int(os.environ.get("MEME_ENGINE_PAGE_LOAD_TIMEOUT", "60")),
        script_timeout_sec=int(os.environ.get("MEME_ENGINE_SCRIPT_TIMEOUT", "30")),
        sleep_min_sec=float(os.environ.get("MEME_ENGINE_SLEEP_MIN", "0.4")),
        sleep_max_sec=float(os.environ.get("MEME_ENGINE_SLEEP_MAX", "1.8")),
        idle_pause_min_sec=float(os.environ.get("MEME_ENGINE_IDLE_MIN", "2.0")),
        idle_pause_max_sec=float(os.environ.get("MEME_ENGINE_IDLE_MAX", "6.0")),
        scroll_step_min_px=int(os.environ.get("MEME_ENGINE_SCROLL_STEP_MIN", "120")),
        scroll_step_max_px=int(os.environ.get("MEME_ENGINE_SCROLL_STEP_MAX", "420")),
        scroll_pause_min_sec=float(os.environ.get("MEME_ENGINE_SCROLL_PAUSE_MIN", "0.15")),
        scroll_pause_max_sec=float(os.environ.get("MEME_ENGINE_SCROLL_PAUSE_MAX", "0.45")),
        viewport_presets=DEFAULT_VIEWPORTS,
    )
