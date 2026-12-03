from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from selenium.webdriver.common.by import By

from modules.browser_manager.config import BrowserConfig, load_browser_config

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver

logger = logging.getLogger(__name__)

@dataclass
class WarmupReport:

    actions_performed: int = 0
    posts_opened: int = 0
    errors: list[str] = field(default_factory=list)

def random_sleep(
    config: BrowserConfig | None = None,
    *,
    min_sec: float | None = None,
    max_sec: float | None = None,
) -> float:
    """Sleep for a random pause drawn from the configured human cadence."""
    cfg = config or load_browser_config()
    low = min_sec if min_sec is not None else cfg.sleep_min_sec
    high = max_sec if max_sec is not None else cfg.sleep_max_sec
    duration = random.uniform(low, high)
    time.sleep(duration)
    return duration

def idle_pause(config: BrowserConfig | None = None) -> float:
    """Long, reading-like pause: the browser just sits on the page."""
    cfg = config or load_browser_config()
    duration = random.uniform(cfg.idle_pause_min_sec, cfg.idle_pause_max_sec)
    time.sleep(duration)
    return duration

def smooth_scroll(
    driver: WebDriver,
    *,
    direction: str = "down",
    steps: int | None = None,
    config: BrowserConfig | None = None,
) -> None:
    """Scroll the page in small human-sized jumps instead of one big move."""
    cfg = config or load_browser_config()
    step_count = steps if steps else random.randint(3, 8)
    sign = 1 if direction == "down" else -1
    for _ in range(step_count):
        pixels = (
            random.randint(cfg.scroll_step_min_px, cfg.scroll_step_max_px) * sign
        )
        driver.execute_script("window.scrollBy(0, arguments[0]);", pixels)
        time.sleep(
            random.uniform(cfg.scroll_pause_min_sec, cfg.scroll_pause_max_sec)
        )

def read_comments(
    driver: WebDriver,
    *,
    rounds: int | None = None,
    config: BrowserConfig | None = None,
) -> None:
    """Scroll down the current page in human-like steps, as if reading.

    Used on post pages to simulate a person reading the content and then
    scrolling through the comment section. Best-effort: never raises.
    """
    cfg = config or load_browser_config()
    step_count = rounds if rounds else random.randint(2, 4)
    try:
        for _ in range(step_count):
            smooth_scroll(
                driver,
                direction="down",
                steps=random.randint(1, 3),
                config=cfg,
            )
            if random.random() < 0.5:
                idle_pause(cfg)
            else:
                random_sleep(cfg)
    except Exception as exc:
        logger.debug("read_comments interrupted: %s", exc)

def _random_card_link(driver: WebDriver, card_link_selectors: tuple[str, ...]):
    """Find one clickable post card on the current feed page."""
    for css in card_link_selectors:
        try:
            links = driver.find_elements(By.CSS_SELECTOR, css)
            usable = [link for link in links if link.get_attribute("href")]
        except Exception:
            continue
        if usable:
            return random.choice(usable)
    return None

def _restore_feed(
    driver: WebDriver, feed_url: str, config: BrowserConfig | None
) -> bool:
    """Make sure the driver is back on the feed page.

    Returns True when the feed page is loaded (or already open).
    """
    cfg = config or load_browser_config()
    try:
        current = (driver.current_url or "").split("?")[0]
        if current.startswith(feed_url.split("?")[0]):
            return True
    except Exception:
        pass
    try:
        driver.get(feed_url)
        random_sleep(cfg, min_sec=1.5, max_sec=4.0)
        return True
    except Exception as exc:
        logger.warning("Could not restore feed %s: %s", feed_url, exc)
        return False

def warmup_browse(
    driver: WebDriver,
    feed_url: str,
    *,
    card_link_selectors: tuple[str, ...],
    config: BrowserConfig | None = None,
) -> WarmupReport:
    """Casually browse the site before collecting anything.

    Performs a random number of human-like actions on the feed page:
    smooth scrolling up/down and occasionally opening a random post,
    "reading" it (including its comments), then going back to the feed.

    Everything is best-effort - any failure is recorded in the report but
    never propagated, so warmup can break nothing downstream.
    """
    cfg = config or load_browser_config()
    report = WarmupReport()
    action_count = random.randint(cfg.warmup_min_actions, cfg.warmup_max_actions)
    for _ in range(action_count):
        try:
            roll = random.random()
            if roll < 0.45:
                link = _random_card_link(driver, card_link_selectors)
                if link is None:
                    continue
                link.click()
                time.sleep(random.uniform(1.5, 4.0))
                read_comments(driver, config=cfg)
                try:
                    driver.back()
                    time.sleep(random.uniform(1.0, 2.5))
                except Exception:
                    pass
                _restore_feed(driver, feed_url, cfg)
                report.posts_opened += 1
            elif roll < 0.7:
                smooth_scroll(
                    driver,
                    direction="down",
                    steps=random.randint(2, 4),
                    config=cfg,
                )
                random_sleep(cfg)
            else:
                smooth_scroll(
                    driver,
                    direction="up",
                    steps=random.randint(1, 3),
                    config=cfg,
                )
                random_sleep(cfg)
            report.actions_performed += 1
        except Exception as exc:
            report.errors.append(str(exc))
            logger.debug("Warmup action failed (continuing): %s", exc)
            continue
    if report.actions_performed or report.posts_opened:
        logger.info(
            "Warmup browse done: actions=%d posts_opened=%d errors=%d",
            report.actions_performed,
            report.posts_opened,
            len(report.errors),
        )
    return report

def peek_post_page(
    driver: WebDriver,
    post_url: str,
    feed_url: str,
    *,
    config: BrowserConfig | None = None,
) -> bool:
    """Open a single post page, glance at its comments, and return to the feed.

    Used during collection with low probability so the browsing pattern does
    not look like a pure harvesting loop. Best-effort; returns True when the
    driver is left on the feed page again.
    """
    cfg = config or load_browser_config()
    try:
        driver.get(post_url)
        time.sleep(random.uniform(1.5, 4.0))
        read_comments(driver, rounds=random.randint(1, 2), config=cfg)
        random_sleep(cfg)
        try:
            driver.back()
            time.sleep(random.uniform(1.0, 2.5))
        except Exception:
            pass
        return _restore_feed(driver, feed_url, cfg)
    except Exception as exc:
        logger.warning("Post peek failed for %s: %s", post_url, exc)
        try:
            driver.get(feed_url)
            random_sleep(cfg, min_sec=1.5, max_sec=4.0)
        except Exception:
            pass
        return False
