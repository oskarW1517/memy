from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from modules.scraper.extraction.two_stage import FeedPostRef, PostPageExtraction
from modules.scraper.jebzdzidy.extractors import (
    _extract_categories,
    _parse_post_time,
    feed_url_for_mode,
)
from modules.scraper.jebzdzidy.feed import JebzdzidyFeedIterator
from modules.scraper.jebzdzidy.media_resolver import (
    JebzdzidyMediaResolver,
    is_jbzd_media_url,
    pick_best_media_url,
)
from modules.scraper.jebzdzidy.normalizers import build_meme_id, normalize_post
from modules.scraper.media.resolution import MediaFidelityTier

class Block4JebzdzidyNormalizerTests(unittest.TestCase):
    def test_build_meme_id(self) -> None:
        self.assertEqual(build_meme_id("4500696"), "jebzdzidy_4500696")

    def test_normalize_from_post_page(self) -> None:
        extracted = PostPageExtraction(
            post_id="4500696",
            canonical_permalink="https://jbzd.com.pl/obr/4500696/test",
            media_url="https://i1.jbzd.com.pl/contents/2026/05/normal/abc.jpg",
            media_type="image",
            title="Test",
            likes_count=19,
            comments_count=3,
            platform_tags=["mem"],
        )
        source = normalize_post(extracted, scrape_mode="top_weekly")
        self.assertEqual(source.platform, "jebzdzidy")
        self.assertEqual(source.likes_count, 19)
        self.assertNotIn("ocr_text", source.to_dict())

    def test_normalize_maps_posted_at_and_categories(self) -> None:
        extracted = PostPageExtraction(
            post_id="4682388",
            canonical_permalink="https://jbzd.com.pl/obr/4682388/test",
            media_url="https://i1.jbzd.com.pl/contents/2026/05/normal/a.jpg",
            media_type="image",
            title="Test",
            likes_count=94,
            comments_count=7,
            posted_at="2026-11-18T18:13:56",
            categories=["Humor"],
            platform_tags=["mem"],
        )
        source = normalize_post(extracted, scrape_mode="top_weekly")
        self.assertEqual(source.post_timestamp, "2026-11-18T18:13:56")
        self.assertEqual(source.categories, ["Humor"])

class Block4JebzdzidyPostTimeTests(unittest.TestCase):
    def _driver_with_time_element(self, data_date=None, text=""):
        element = MagicMock()
        element.get_attribute.return_value = data_date
        element.text = text
        driver = MagicMock()
        driver.find_element.return_value = element
        return driver

    def test_parse_post_time_prefers_data_date_attribute(self) -> None:
        driver = self._driver_with_time_element(
            data_date="2026-11-18 18:13:56", text="22 godz."
        )
        self.assertEqual(_parse_post_time(driver), "2026-11-18T18:13:56")

    def test_parse_post_time_relative_fallback(self) -> None:
        driver = self._driver_with_time_element(data_date=None, text="45 min.")
        parsed = _parse_post_time(driver)
        assert parsed is not None
        from datetime import datetime, timedelta, timezone

        delta = datetime.now(timezone.utc) - datetime.fromisoformat(parsed)
        self.assertLess(abs(delta - timedelta(minutes=45)).total_seconds(), 120)

    def test_parse_post_time_missing_returns_none(self) -> None:
        driver = MagicMock()
        from selenium.common.exceptions import NoSuchElementException

        driver.find_element.side_effect = NoSuchElementException("no time")
        self.assertIsNone(_parse_post_time(driver))

class Block4JebzdzidyCategoryTests(unittest.TestCase):
    def test_extract_categories_in_order_and_deduped(self) -> None:
        elements = [MagicMock(), MagicMock()]
        elements[0].text = "Humor"
        elements[1].text = "Video"
        driver = MagicMock()
        driver.find_elements.return_value = elements
        self.assertEqual(_extract_categories(driver), ["Humor", "Video"])

    def test_extract_categories_dedupes_repeats(self) -> None:
        first, second = MagicMock(), MagicMock()
        first.text = "Humor"
        second.text = "Humor"
        driver = MagicMock()
        driver.find_elements.return_value = [first, second]
        self.assertEqual(_extract_categories(driver), ["Humor"])

class Block4JebzdzidyMediaResolverTests(unittest.TestCase):
    def test_small_to_normal_upgrade(self) -> None:
        small = "https://i1.jbzd.com.pl/contents/2026/05/small/abc.jpg"
        meta = JebzdzidyMediaResolver().resolve(original_url=small)
        self.assertIn("/normal/", meta.preferred_download_url or "")
        self.assertEqual(meta.quality_tier, MediaFidelityTier.CANONICAL)

    def test_pick_best_prefers_normal(self) -> None:
        urls = [
            "https://i1.jbzd.com.pl/contents/2026/05/small/x.jpg",
            "https://i1.jbzd.com.pl/contents/2026/05/normal/x.jpg",
        ]
        best = pick_best_media_url(urls)
        assert best is not None
        self.assertIn("/normal/", best)

    def test_rejects_ui_assets(self) -> None:
        self.assertFalse(
            is_jbzd_media_url("https://jbzd.com.pl/images/coins/coin.png")
        )

class Block4JebzdzidyFeedTests(unittest.TestCase):
    def test_feed_url_canonical_origin(self) -> None:
        url = feed_url_for_mode("top_weekly")
        self.assertTrue(url.startswith("https://jbzd.com.pl"))

    def test_feed_iterator_dedupes(self) -> None:
        driver = MagicMock()
        batch1 = [
            FeedPostRef("1", "https://jbzd.com.pl/obr/1/a"),
            FeedPostRef("2", "https://jbzd.com.pl/obr/2/b"),
        ]
        batch2 = [
            FeedPostRef("1", "https://jbzd.com.pl/obr/1/a"),
            FeedPostRef("3", "https://jbzd.com.pl/obr/3/c"),
        ]

        with patch(
            "modules.scraper.jebzdzidy.feed.discover_feed_posts",
            side_effect=[batch1, batch2, []],
        ), patch("modules.scraper.jebzdzidy.feed.random_sleep"), patch(
            "modules.scraper.jebzdzidy.feed.smooth_scroll"
        ), patch("modules.scraper.jebzdzidy.feed.idle_pause"):
            refs = list(JebzdzidyFeedIterator(driver, limit=3, max_scroll_rounds=3))

        self.assertEqual([r.post_id for r in refs], ["1", "2", "3"])

class Block4JebzdzidyRunIsolationTests(unittest.TestCase):
    def test_one_failing_post_does_not_abort_run(self) -> None:
        from modules.browser_manager.session_mode import BrowserSessionMode
        from modules.scraper.context import ScrapeContext
        from modules.scraper.jebzdzidy.scraper import JebzdzidyScraper
        from modules.scraper.scrape_config import ScrapeTarget

        scraper = JebzdzidyScraper(database=MagicMock())
        context = ScrapeContext(
            platform="jebzdzidy",
            persona_id="persona-1",
            mode=BrowserSessionMode.ANONYMOUS,
            interactive=False,
        )
        target = ScrapeTarget(
            platform="jebzdzidy",
            enabled=True,
            mode="trending",
            limit=3,
            persona_id="persona-1",
        )

        refs = [FeedPostRef(post_id="4500696"), FeedPostRef(post_id="4682388")]
        driver = MagicMock()
        with patch.object(scraper, "with_browser") as wb, patch(
            "modules.scraper.jebzdzidy.scraper.MemeRepository"
        ) as repo_cls, patch(
            "modules.scraper.jebzdzidy.scraper.warmup_browse"
        ), patch(
            "modules.scraper.jebzdzidy.feed.JebzdzidyFeedIterator",
            return_value=iter(refs),
        ), patch.object(scraper, "_open_feed"), patch.object(
            scraper,
            "_process_post",
            side_effect=[RuntimeError("boom"), "collected"],
        ) as process:
            wb.return_value.__enter__.return_value = driver
            repo_cls.return_value.exists_by_platform_post.return_value = False
            result = scraper.run(context, target)

        # The first post raised; the run must have continued and collected the
        # second one instead of aborting with everything uncommitted.
        self.assertEqual(result.collected, 1)
        self.assertEqual(result.failed, 1)
        self.assertEqual(process.call_count, 2)


if __name__ == "__main__":
    unittest.main()
