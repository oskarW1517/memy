from __future__ import annotations

import logging
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING

from modules.browser_manager.config import load_browser_config
from modules.database.connection import Database
from modules.database.meme_repository import MemeRepository
from modules.scraper.base import BasePlatformScraper
from modules.scraper.consent import default_consent_handler, ensure_consent_clear, prompt_human_resume
from modules.scraper.consent.handler import ConsentOutcome
from modules.scraper.context import ScrapeContext
from modules.scraper.human_behavior import read_comments, warmup_browse
from modules.scraper.media.stream_downloader import MediaDownloadError
from modules.scraper.observability import ScrapeObservabilityNotes
from modules.scraper.extraction.two_stage import FeedPostRef
from modules.scraper.jebzdzidy import feed, normalizers
from modules.scraper.jebzdzidy.downloader import download_post_media
from modules.scraper.jebzdzidy.extractors import extract_post_page, feed_url_for_mode
from modules.scraper.jebzdzidy.selectors import FEED_POST_LINK_SELECTORS
from modules.scraper.persistence import save_source_to_database
from modules.scraper.scrape_config import ScrapeTarget
from modules.scraper.snapshots import write_scrape_snapshot

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver

logger = logging.getLogger(__name__)

@dataclass
class JebzdzidyScrapeResult:
    collected: int
    skipped_existing: int
    skipped_gated: int
    failed: int
    post_ids: list[str]

class JebzdzidyScraper(BasePlatformScraper):

    platform = "jebzdzidy"

    def __init__(self, database: Database | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self._database = database

    def run(
        self,
        context: ScrapeContext,
        target: ScrapeTarget,
    ) -> JebzdzidyScrapeResult:
        if context.platform != self.platform:
            raise ValueError(f"Expected platform jebzdzidy, got {context.platform}")

        db = self._database or Database()
        own_db = self._database is None

        try:
            repo = MemeRepository(db.connection)
            known = repo.known_post_ids(self.platform)

            result = JebzdzidyScrapeResult(
                collected=0,
                skipped_existing=0,
                skipped_gated=0,
                failed=0,
                post_ids=[],
            )

            feed_url = feed_url_for_mode(target.mode)
            browser_cfg = load_browser_config()

            with self.with_browser(context) as driver:
                self._open_feed(driver, feed_url, interactive=context.interactive)
                warmup_browse(
                    driver,
                    feed_url,
                    card_link_selectors=FEED_POST_LINK_SELECTORS,
                )

                iterator = feed.JebzdzidyFeedIterator(
                    driver,
                    limit=target.limit,
                    already_known=known,
                )

                for ref in iterator:
                    if repo.exists_by_platform_post(self.platform, ref.post_id):
                        result.skipped_existing += 1
                        continue

                    try:
                        outcome = self._process_post(
                            driver,
                            ref,
                            scrape_mode=target.mode,
                            connection=db.connection,
                            browser_cfg=browser_cfg,
                        )
                    except Exception:
                        # One bad post must not abort the whole run and lose
                        # everything collected so far.
                        logger.exception("Failed to process JBZD post %s", ref.post_id)
                        result.failed += 1
                        continue

                    if outcome == "collected":
                        result.collected += 1
                        result.post_ids.append(ref.post_id)
                    elif outcome == "gated":
                        result.skipped_gated += 1
                    else:
                        result.failed += 1

                db.connection.commit()
            return result
        finally:
            if own_db:
                db.close()

    def _open_feed(self, driver: WebDriver, feed_url: str, *, interactive: bool = True) -> None:
        logger.info("Opening JBZD feed: %s", feed_url)
        driver.get(feed_url)
        consent = ensure_consent_clear(
            driver, default_consent_handler(), interactive=True
        )
        if consent.outcome is ConsentOutcome.REQUIRES_HUMAN:
            message = consent.message or "Consent overlay requires manual dismissal."
            if not interactive:
                logger.warning(
                    "Consent (%s) requires human; continuing without pause.",
                    consent.provider.value,
                )
            elif not prompt_human_resume(message):
                raise RuntimeError(
                    f"Scrape aborted: consent ({consent.provider.value}) requires human and operator chose abort."
                )
        elif consent.outcome not in (
            ConsentOutcome.NOT_PRESENT,
            ConsentOutcome.DISMISSED,
        ):
            logger.warning(
                "Consent not cleared (%s): %s",
                consent.provider.value,
                consent.message,
            )

    def _process_post(
        self,
        driver: WebDriver,
        ref: FeedPostRef,
        *,
        scrape_mode: str,
        connection,
        browser_cfg,
    ) -> str:
        observability = ScrapeObservabilityNotes(platform=self.platform)
        observability.two_stage_extraction = True
        observability.extraction_stage = "post_page"

        # Human-like behavior: while we are on the post page anyway, sometimes
        # scroll through the comments like a person reading them.
        hook = None
        if random.random() < browser_cfg.comment_peek_chance:
            hook = lambda drv: read_comments(drv)  # noqa: E731

        extracted = extract_post_page(driver, ref, post_visit_hook=hook)
        if extracted is None:
            observability.mark_fallback("post page extraction returned None")
            return "failed"

        if extracted.expand_click_required:
            observability.mark_expand_click()

        if not extracted.media_url:
            if extracted.page_html and "zaloguj" in extracted.page_html.lower():
                observability.mark_fallback("login-gated post skipped")
                return "gated"
            logger.warning("No media URL for post %s", ref.post_id)
            return "failed"

        source = normalizers.normalize_post(extracted, scrape_mode=scrape_mode)
        resolution = None

        try:
            download, resolution = download_post_media(
                extracted.media_url,
                meme_id=source.meme_id,
            )
            source = normalizers.normalize_post(
                extracted,
                scrape_mode=scrape_mode,
                local_file_path=str(download.path),
                mime_type=download.mime_type,
                media_url=resolution.preferred_download_url or extracted.media_url,
            )
        except MediaDownloadError as exc:
            observability.mark_fallback(f"media download failed: {exc}")
            logger.error("Media download failed for %s: %s", ref.post_id, exc)
            return "failed"

        page_html = extracted.page_html or ref.feed_card_html or ""
        write_scrape_snapshot(
            source,
            page_html=page_html,
            media_resolution=resolution,
            observability=observability,
        )
        save_source_to_database(connection, source)
        logger.info("Saved %s from post %s", source.meme_id, ref.post_id)
        return "collected"
