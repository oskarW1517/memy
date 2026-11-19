"""
Lightweight human-mimic helpers (V1).

Random sleeps, viewport variance, smooth scrolling, idle pauses only.
No fake mouse AI, fingerprint rotation, or anti-detect systems.
"""

from __future__ import annotations

import random
import time
from typing import TYPE_CHECKING

from modules.browser_manager.config import BrowserConfig, load_browser_config

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver


def random_sleep(
    config: BrowserConfig | None = None,
    *,
    min_sec: float | None = None,
    max_sec: float | None = None,
) -> float:
    """Sleep a random duration and return seconds slept."""
    cfg = config or load_browser_config()
    low = min_sec if min_sec is not None else cfg.sleep_min_sec
    high = max_sec if max_sec is not None else cfg.sleep_max_sec
    duration = random.uniform(low, high)
    time.sleep(duration)
    return duration


def idle_pause(config: BrowserConfig | None = None) -> float:
    """Occasional longer pause simulating user idle time."""
    cfg = config or load_browser_config()
    duration = random.uniform(cfg.idle_pause_min_sec, cfg.idle_pause_max_sec)
    time.sleep(duration)
    return duration


def pick_viewport(config: BrowserConfig | None = None) -> tuple[int, int]:
    """Return a random (width, height) from configured presets."""
    cfg = config or load_browser_config()
    return random.choice(cfg.viewport_presets)


def apply_viewport(driver: WebDriver, config: BrowserConfig | None = None) -> tuple[int, int]:
    width, height = pick_viewport(config)
    driver.set_window_size(width, height)
    return width, height


def smooth_scroll(
    driver: WebDriver,
    *,
    direction: str = "down",
    steps: int | None = None,
    config: BrowserConfig | None = None,
) -> None:
    """
    Scroll in small increments with pauses (not instant jump).
    """
    cfg = config or load_browser_config()
    step_count = steps or random.randint(3, 8)
    sign = 1 if direction == "down" else -1

    for _ in range(step_count):
        pixels = random.randint(cfg.scroll_step_min_px, cfg.scroll_step_max_px) * sign
        driver.execute_script("window.scrollBy(0, arguments[0]);", pixels)
        time.sleep(random.uniform(cfg.scroll_pause_min_sec, cfg.scroll_pause_max_sec))
