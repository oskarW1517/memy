from __future__ import annotations

import os
from dataclasses import dataclass

from modules.database.config import _load_dotenv_file

@dataclass(frozen=True)
class BrowserConfig:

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
    warmup_min_actions: int
    warmup_max_actions: int
    comment_peek_chance: float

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
        sleep_min_sec=float(os.environ.get("MEME_ENGINE_SLEEP_MIN", "0.6")),
        sleep_max_sec=float(os.environ.get("MEME_ENGINE_SLEEP_MAX", "2.5")),
        idle_pause_min_sec=float(os.environ.get("MEME_ENGINE_IDLE_MIN", "3.0")),
        idle_pause_max_sec=float(os.environ.get("MEME_ENGINE_IDLE_MAX", "9.0")),
        scroll_step_min_px=int(os.environ.get("MEME_ENGINE_SCROLL_STEP_MIN", "120")),
        scroll_step_max_px=int(os.environ.get("MEME_ENGINE_SCROLL_STEP_MAX", "420")),
        scroll_pause_min_sec=float(os.environ.get("MEME_ENGINE_SCROLL_PAUSE_MIN", "0.2")),
        scroll_pause_max_sec=float(os.environ.get("MEME_ENGINE_SCROLL_PAUSE_MAX", "0.6")),
        viewport_presets=DEFAULT_VIEWPORTS,
        warmup_min_actions=int(os.environ.get("MEME_ENGINE_WARMUP_MIN_ACTIONS", "2")),
        warmup_max_actions=int(os.environ.get("MEME_ENGINE_WARMUP_MAX_ACTIONS", "5")),
        comment_peek_chance=float(
            os.environ.get("MEME_ENGINE_COMMENT_PEEK_CHANCE", "0.3")
        ),
    )
