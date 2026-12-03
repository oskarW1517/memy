from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from selenium.common.exceptions import StaleElementReferenceException

from modules.scraper.metadata.source_schema import SourceMetadata
from modules.scraper.ninegag.extractors import RawPostData
from modules.scraper.ninegag.feed import NineGagFeedIterator
from modules.scraper.ninegag.normalizers import build_meme_id, normalize_post
from modules.scraper.platforms.registry import get_platform_capabilities
from modules.scraper.snapshots import write_scrape_snapshot

class Block3NineGagNormalizerTests(unittest.TestCase):
    def test_build_meme_id(self) -> None:
        self.assertTrue(build_meme_id("9gag", "abc123").startswith("9gag_"))

    def test_normalize_post_source_only_fields(self) -> None:
        raw = RawPostData(
            post_id="abc123",
            source_url="https://9gag.com/gag/abc123",
            media_url="https://img-9gag-fun.9cache.com/photo.jpg",
            media_type="image",
            title="Test meme",
            author_username="memer",
            likes_count=100,
            comments_count=5,
            platform_tags=["funny"],
            outer_html="<article></article>",
        )
        source = normalize_post(raw, scrape_mode="top_weekly")
        self.assertEqual(source.platform, "9gag")
        self.assertEqual(source.likes_count, 100)
        self.assertNotIn("ocr_text", source.to_dict())

class Block3FeedDedupeTests(unittest.TestCase):
    def test_feed_iterator_dedupes_and_respects_limit(self) -> None:
        driver = MagicMock()

        with patch(
            "modules.scraper.ninegag.feed.discover_feed_items",
            side_effect=[
                [
                    type("I", (), {"post_id": "p1", "source_url": None})(),
                    type("I", (), {"post_id": "p2", "source_url": None})(),
                ],
                [
                    type("I", (), {"post_id": "p1", "source_url": None})(),
                    type("I", (), {"post_id": "p3", "source_url": None})(),
                ],
                [],
            ],
        ), patch("modules.scraper.ninegag.feed.random_sleep"), patch(
            "modules.scraper.ninegag.feed.smooth_scroll"
        ), patch("modules.scraper.ninegag.feed.idle_pause"):
            collected = list(
                NineGagFeedIterator(driver, limit=3, max_scroll_rounds=3)
            )

        self.assertEqual(collected, ["p1", "p2", "p3"])

class Block3SnapshotTests(unittest.TestCase):
    def test_write_scrape_snapshot_files(self) -> None:
        source = SourceMetadata(
            meme_id="9gag_test1",
            platform="9gag",
            source_url="https://9gag.com/gag/test1",
            original_post_id="test1",
            media_url="https://example.com/a.jpg",
            media_type="image",
            scrape_mode="trending",
            scraped_at="2026-05-24T12:00:00+00:00",
        )
        with tempfile.TemporaryDirectory() as tmp:
            with patch(
                "modules.scraper.snapshots.scrape_snapshots_dir",
                return_value=Path(tmp).joinpath("9gag", "9gag_test1"),
            ):
                paths = write_scrape_snapshot(source, page_html="<html/>")

            self.assertTrue(paths.source_metadata_json.is_file())
            data = json.loads(paths.source_metadata_json.read_text(encoding="utf-8"))
            self.assertEqual(data["original_post_id"], "test1")
            self.assertTrue(paths.page_html_gz.is_file())

class Block3PlatformCapabilitiesTests(unittest.TestCase):
    def test_ninegag_capabilities(self) -> None:
        caps = get_platform_capabilities("9gag")
        self.assertTrue(caps.supports_video)
        self.assertFalse(caps.requires_login)

class Block3NineGagMediaResolverTests(unittest.TestCase):

    def _resolve(self, url: str, post_id: str | None = None):
        from modules.scraper.ninegag.media_resolver import NineGagMediaResolver

        return NineGagMediaResolver().resolve(original_url=url, post_id=post_id)

    def test_thumbnail_upgraded_via_post_id(self) -> None:
        thumb = (
            "https://miscmedia-9gag-fun.9cache.com/images/thumbnail-facebook/"
            "1685593389.6421_XAHana_100x100.jpg"
        )
        resolved = self._resolve(thumb, post_id="mWNGoj")
        self.assertEqual(
            resolved.preferred_download_url,
            "https://img-9gag-fun.9cache.com/photo/mWNGoj_460s.jpg",
        )
        self.assertEqual(resolved.quality_tier.value, "canonical")

    def test_thumbnail_without_post_id_falls_back_to_thumbnail(self) -> None:
        thumb = (
            "https://miscmedia-9gag-fun.9cache.com/images/thumbnail-facebook/"
            "1685593389.6421_XAHana_100x100.jpg"
        )
        resolved = self._resolve(thumb)
        self.assertEqual(resolved.preferred_download_url, thumb)

    def test_full_size_photo_url_kept_as_canonical(self) -> None:
        url = "https://img-9gag-fun.9cache.com/photo/amWNGoj_460s.jpg"
        resolved = self._resolve(url, post_id="mWNGoj")
        self.assertEqual(resolved.preferred_download_url, url)

    def test_video_url_not_upgraded(self) -> None:
        url = "https://video-9gag-fun.9cache.com/video/abc123.mp4"
        resolved = self._resolve(url, post_id="abc123")
        self.assertEqual(resolved.preferred_download_url, url)

class Block3NineGagStaleRetryTests(unittest.TestCase):
    """Regression tests for bounded StaleElementReferenceException retries."""

    def test_gives_up_after_bounded_retries(self) -> None:
        from modules.scraper.ninegag import extractors

        element = MagicMock()
        element.find_element.side_effect = StaleElementReferenceException("stale")

        with patch.object(
            extractors, "find_post_element", return_value=element
        ), patch.object(extractors, "random_sleep") as sleep:
            result = extractors.extract_post(MagicMock(), "abc123")

        self.assertIsNone(result)
        # One human-like pause per retry; the final attempt gives up without
        # sleeping. The key regression guard is that this returns at all
        # instead of recursing forever on a perpetually stale feed.
        self.assertEqual(sleep.call_count, extractors.MAX_STALE_RETRIES - 1)

    def test_recovers_after_single_stale_read(self) -> None:
        from modules.scraper.ninegag import extractors

        img = MagicMock()
        img.text = ""
        img.get_attribute.return_value = (
            "https://img-9gag-fun.9cache.com/photo.jpg"
        )
        fallback = MagicMock()
        fallback.text = ""
        fallback.get_attribute.return_value = ""

        element = MagicMock()
        # First read hits a feed re-render (stale); the retry reads fine and
        # completes extraction normally.
        element.find_element.side_effect = [
            StaleElementReferenceException("stale"),
        ] + [fallback] * 100
        element.find_elements.return_value = [img]

        with patch.object(
            extractors, "find_post_element", return_value=element
        ), patch.object(extractors, "random_sleep") as sleep:
            result = extractors.extract_post(MagicMock(), "abc123")

        self.assertIsNotNone(result)
        self.assertEqual(sleep.call_count, 1)
        if result is not None:
            self.assertEqual(
                result.media_url,
                "https://img-9gag-fun.9cache.com/photo.jpg",
            )


class Block3NineGagRunIsolationTests(unittest.TestCase):
    def test_one_failing_post_does_not_abort_run(self) -> None:
        from modules.browser_manager.session_mode import BrowserSessionMode
        from modules.scraper.context import ScrapeContext
        from modules.scraper.ninegag.scraper import NineGagScraper
        from modules.scraper.scrape_config import ScrapeTarget

        scraper = NineGagScraper(database=MagicMock())
        context = ScrapeContext(
            platform="9gag",
            persona_id="persona-1",
            mode=BrowserSessionMode.ANONYMOUS,
            interactive=False,
        )
        target = ScrapeTarget(
            platform="9gag",
            enabled=True,
            mode="trending",
            limit=3,
            persona_id="persona-1",
        )

        driver = MagicMock()
        with patch.object(scraper, "with_browser") as wb, patch(
            "modules.scraper.ninegag.scraper.MemeRepository"
        ) as repo_cls, patch(
            "modules.scraper.ninegag.scraper.warmup_browse"
        ), patch(
            "modules.scraper.ninegag.feed.NineGagFeedIterator",
            return_value=iter(["p1", "p2"]),
        ), patch.object(scraper, "_open_feed"), patch(
            "modules.scraper.ninegag.scraper.peek_post_page"
        ), patch.object(
            scraper,
            "_process_post",
            side_effect=[RuntimeError("boom"), True],
        ) as process:
            wb.return_value.__enter__.return_value = driver
            repo_cls.return_value.exists_by_platform_post.return_value = False
            result = scraper.run(context, target)

        # The first post raised; the run must have continued and collected p2.
        self.assertEqual(result.collected, 1)
        self.assertEqual(result.failed, 1)
        self.assertEqual(process.call_count, 2)


if __name__ == "__main__":
    unittest.main()
