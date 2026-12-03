from __future__ import annotations

import unittest
from dataclasses import replace
from unittest.mock import patch

from modules.browser_manager.config import DEFAULT_VIEWPORTS, BrowserConfig
from modules.scraper.human_behavior import (
    WarmupReport,
    _restore_feed,
    idle_pause,
    peek_post_page,
    read_comments,
    random_sleep,
    smooth_scroll,
    warmup_browse,
)

FEED_URL = "https://jbzd.com.pl/obr/humor"
POST_URL = "https://jbzd.com.pl/post/4500696"

# Zero-length pauses keep the suite fast; the pacing logic is still exercised
# because every bound is asserted explicitly.
BASE_CONFIG = BrowserConfig(
    headed=False,
    page_load_timeout_sec=60,
    script_timeout_sec=30,
    sleep_min_sec=0.0,
    sleep_max_sec=0.0,
    idle_pause_min_sec=0.0,
    idle_pause_max_sec=0.0,
    scroll_step_min_px=100,
    scroll_step_max_px=100,
    scroll_pause_min_sec=0.0,
    scroll_pause_max_sec=0.0,
    viewport_presets=DEFAULT_VIEWPORTS,
    warmup_min_actions=1,
    warmup_max_actions=1,
    comment_peek_chance=0.3,
)

class FakeDriver:
    """Minimal WebDriver stand-in recording what the human-behavior layer did."""

    def __init__(self, links=(), fail_on=()):
        self.current_url = FEED_URL
        self.links = list(links)
        self.fail_on = set(fail_on)
        self.visited: list[str] = []
        self.scrolled: list[int] = []

    def _fail_if(self, name: str) -> None:
        if name in self.fail_on:
            raise RuntimeError(f"simulated {name} failure")

    def get(self, url: str) -> None:
        self._fail_if("get")
        self.visited.append(url)
        self.current_url = url

    def back(self) -> None:
        self._fail_if("back")
        self.current_url = FEED_URL

    def execute_script(self, script: str, *args) -> None:
        self._fail_if("scroll")
        self.scrolled.append(args[0])

    def find_elements(self, by, css_selector: str):
        self._fail_if("find")
        return self.links

class FakeLink:
    def __init__(self, driver: FakeDriver, href: str):
        self.driver = driver
        self.href = href

    def get_attribute(self, name: str):
        return self.href if name == "href" else None

    def click(self) -> None:
        self.driver.visited.append(self.href)
        self.driver.current_url = self.href


class PauseTests(unittest.TestCase):
    def test_random_sleep_uses_configured_bounds(self) -> None:
        config = replace(BASE_CONFIG, sleep_min_sec=1.0, sleep_max_sec=1.0)
        with patch("modules.scraper.human_behavior.time.sleep") as slept:
            duration = random_sleep(config)
        self.assertEqual(duration, 1.0)
        slept.assert_called_once_with(1.0)

    def test_random_sleep_overrides_take_precedence(self) -> None:
        config = replace(BASE_CONFIG, sleep_min_sec=9.0, sleep_max_sec=9.0)
        with patch("modules.scraper.human_behavior.time.sleep") as slept:
            duration = random_sleep(config, min_sec=1.5, max_sec=1.5)
        self.assertEqual(duration, 1.5)
        slept.assert_called_once_with(1.5)

    def test_idle_pause_uses_idle_bounds(self) -> None:
        config = replace(
            BASE_CONFIG, idle_pause_min_sec=2.0, idle_pause_max_sec=2.0
        )
        with patch("modules.scraper.human_behavior.time.sleep") as slept:
            duration = idle_pause(config)
        self.assertEqual(duration, 2.0)
        slept.assert_called_once_with(2.0)

class SmoothScrollTests(unittest.TestCase):
    def test_smooth_scroll_step_sizes_and_directions(self) -> None:
        down = FakeDriver()
        with patch("modules.scraper.human_behavior.time.sleep"):
            smooth_scroll(down, direction="down", steps=3, config=BASE_CONFIG)
            up = FakeDriver()
            smooth_scroll(up, direction="up", steps=2, config=BASE_CONFIG)

        self.assertEqual(down.scrolled, [100, 100, 100])
        self.assertEqual(up.scrolled, [-100, -100])

    def test_read_comments_scrolls_down(self) -> None:
        driver = FakeDriver()
        with patch("modules.scraper.human_behavior.time.sleep"):
            read_comments(driver, rounds=2, config=BASE_CONFIG)

        self.assertTrue(driver.scrolled)
        self.assertTrue(all(pixels > 0 for pixels in driver.scrolled))

    def test_read_comments_never_raises(self) -> None:
        driver = FakeDriver(fail_on=("scroll", "get"))
        with patch("modules.scraper.human_behavior.time.sleep"):
            self.assertIsNone(read_comments(driver, rounds=3, config=BASE_CONFIG))
        self.assertEqual(driver.scrolled, [])


class WarmupBrowseTests(unittest.TestCase):
    def test_warmup_report_defaults_are_independent(self) -> None:
        first = WarmupReport()
        second = WarmupReport()

        self.assertEqual(first.actions_performed, 0)
        self.assertEqual(first.posts_opened, 0)
        self.assertEqual(first.errors, [])

        first.errors.append("boom")
        self.assertEqual(second.errors, [])

    def test_warmup_browse_opens_random_post_and_returns_to_feed(self) -> None:
        driver = FakeDriver()
        driver.links = [FakeLink(driver, POST_URL)]

        with patch(
            "modules.scraper.human_behavior.time.sleep"
        ), patch("random.random", return_value=0.0):
            report = warmup_browse(
                driver,
                FEED_URL,
                card_link_selectors=("article a[href]",),
                config=BASE_CONFIG,
            )

        self.assertEqual(report.posts_opened, 1)
        self.assertEqual(report.actions_performed, 1)
        self.assertEqual(report.errors, [])
        self.assertIn(POST_URL, driver.visited)
        self.assertEqual(driver.current_url, FEED_URL)

    def test_warmup_browse_never_raises_when_driver_fails(self) -> None:
        driver = FakeDriver(fail_on=("scroll", "find", "get", "back"))

        with patch(
            "modules.scraper.human_behavior.time.sleep"
        ), patch("random.random", return_value=0.5):
            report = warmup_browse(
                driver,
                FEED_URL,
                card_link_selectors=("article a[href]",),
                config=BASE_CONFIG,
            )

        self.assertIsInstance(report, WarmupReport)
        self.assertEqual(len(report.errors), 1)
        self.assertEqual(report.actions_performed, 0)

    def test_warmup_browse_without_card_links_does_nothing(self) -> None:
        driver = FakeDriver()

        with patch(
            "modules.scraper.human_behavior.time.sleep"
        ), patch("random.random", return_value=0.0):
            report = warmup_browse(
                driver,
                FEED_URL,
                card_link_selectors=("article a[href]",),
                config=BASE_CONFIG,
            )

        self.assertEqual(report.actions_performed, 0)
        self.assertEqual(report.posts_opened, 0)
        self.assertEqual(report.errors, [])
        self.assertEqual(driver.visited, [])

class FeedRestoreTests(unittest.TestCase):
    def test_restore_feed_skips_reload_when_already_on_feed(self) -> None:
        driver = FakeDriver()
        driver.current_url = f"{FEED_URL}?sort=hot"

        restored = _restore_feed(driver, FEED_URL, BASE_CONFIG)

        self.assertTrue(restored)
        self.assertEqual(driver.visited, [])

    def test_restore_feed_reloads_feed_when_elsewhere(self) -> None:
        driver = FakeDriver()
        driver.current_url = POST_URL

        with patch("modules.scraper.human_behavior.time.sleep"):
            restored = _restore_feed(driver, FEED_URL, BASE_CONFIG)

        self.assertTrue(restored)
        self.assertEqual(driver.visited, [FEED_URL])

    def test_restore_feed_reports_failure_when_navigation_breaks(self) -> None:
        driver = FakeDriver(fail_on=("get",))
        driver.current_url = POST_URL

        with patch("modules.scraper.human_behavior.time.sleep"):
            restored = _restore_feed(driver, FEED_URL, BASE_CONFIG)

        self.assertFalse(restored)

class PeekPostPageTests(unittest.TestCase):
    def test_peek_post_page_recovers_to_feed_when_back_fails(self) -> None:
        driver = FakeDriver(fail_on=("back",))

        with patch("modules.scraper.human_behavior.time.sleep"):
            ok = peek_post_page(driver, POST_URL, FEED_URL, config=BASE_CONFIG)

        self.assertTrue(ok)
        self.assertEqual(driver.current_url, FEED_URL)
        self.assertEqual(driver.visited, [POST_URL, FEED_URL])

    def test_peek_post_page_returns_false_when_navigation_fails(self) -> None:
        driver = FakeDriver(fail_on=("get",))

        with patch("modules.scraper.human_behavior.time.sleep"):
            ok = peek_post_page(driver, POST_URL, FEED_URL, config=BASE_CONFIG)

        self.assertFalse(ok)

    def test_peek_post_page_reads_comments_on_the_post(self) -> None:
        driver = FakeDriver()

        with patch("modules.scraper.human_behavior.time.sleep"):
            peek_post_page(driver, POST_URL, FEED_URL, config=BASE_CONFIG)

        self.assertTrue(driver.scrolled)
        # driver.back() succeeded, so _restore_feed finds the feed already open
        # and does not reload it.
        self.assertEqual(driver.visited, [POST_URL])
        self.assertEqual(driver.current_url, FEED_URL)

if __name__ == "__main__":
    unittest.main()

