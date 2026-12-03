from __future__ import annotations

import logging
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING

from modules.browser_manager.config import load_browser_config
from modules.database.connection import Database
from modules.scraper.base import BasePlatformScraper
from modules.scraper.consent import default_consent_handler, ensure_consent_clear, prompt_human_resume
from modules.scraper.consent.handler import ConsentOutcome
from modules.scraper.context import ScrapeContext
from modules.scraper.human_behavior import peek_post_page, warmup_browse
from modules.scraper.media.stream_downloader import MediaDownloadError
from modules.scraper.ninegag import extractors, feed, normalizers
from modules.scraper.ninegag.downloader import download_post_media
from modules.scraper.ninegag.extractors import feed_url_for_mode
from modules.scraper.ninegag.selectors import POST_LINK_SELECTORS
from modules.scraper.persistence import save_source_to_database
from modules.scraper.scrape_config import ScrapeTarget
from modules.scraper.snapshots import write_scrape_snapshot
from modules.database.meme_repository import MemeRepository

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver

logger = logging.getLogger(__name__)

@dataclass
class NineGagScrapeResult:
    collected: int
    skipped_existing: int
    failed: int
    post_ids: list[str]

class NineGagScraper(BasePlatformScraper):

    platform = "9gag"

    def __init__(self, database: Database | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self._database = database

    def run(
        self,
        context: ScrapeContext,
        target: ScrapeTarget,
    ) -> NineGagScrapeResult:
        if context.platform != self.platform:
            raise ValueError(f"Expected platform 9gag, got {context.platform}")

        db = self._database or Database()
        own_db = self._database is None

        try:
            repo = MemeRepository(db.connection)
            known = repo.known_post_ids(self.platform)

            result = NineGagScrapeResult(
                collected=0,
                skipped_existing=0,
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
                    card_link_selectors=POST_LINK_SELECTORS,
                )

                iterator = feed.NineGagFeedIterator(
                    driver,
                    limit=target.limit,
                    already_known=known,
                )

                for post_id in iterator:
                    if repo.exists_by_platform_post(self.platform, post_id):
                        result.skipped_existing += 1
                        continue

                    try:
                        processed = self._process_post(
                            driver,
                            post_id,
                            scrape_mode=target.mode,
                            connection=db.connection,
                        )
                    except Exception:
                        # One bad post must not abort the whole run and lose
                        # everything collected so far.
                        logger.exception("Failed to process 9gag post %s", post_id)
                        result.failed += 1
                        continue

                    if processed:
                        result.collected += 1
                        result.post_ids.append(post_id)
                        # Human-like behavior: sometimes a person opens the post
                        # they just saw, glances at the comments, then goes back.
                        # Half as often as jebzdzidy's comment reading; setting
                        # comment_peek_chance to 0 disables it entirely.
                        if random.random() < browser_cfg.comment_peek_chance / 2:
                            peek_post_page(
                                driver,
                                f"https://9gag.com/gag/{post_id}",
                                feed_url,
                            )
                    else:
                        result.failed += 1

                db.connection.commit()
            return result
        finally:
            if own_db:
                db.close()

    def _open_feed(self, driver: WebDriver, feed_url: str, *, interactive: bool = True) -> None:
        logger.info("Opening 9gag feed: %s", feed_url)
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
        post_id: str,
        *,
        scrape_mode: str,
        connection,
    ) -> bool:
        raw = extractors.extract_post(driver, post_id)
        if raw is None or not raw.media_url:
            logger.warning("Could not extract post %s", post_id)
            return False

        source = normalizers.normalize_post(raw, scrape_mode=scrape_mode)

        resolution = None
        try:
            download, resolution = download_post_media(
                raw.media_url,
                meme_id=source.meme_id,
                post_id=post_id,
            )
            source = normalizers.normalize_post(
                raw,
                scrape_mode=scrape_mode,
                local_file_path=str(download.path),
                mime_type=download.mime_type,
                media_url=resolution.preferred_download_url or raw.media_url,
            )
        except MediaDownloadError as exc:
            logger.error("Media download failed for %s: %s", post_id, exc)
            return False

        write_scrape_snapshot(
            source,
            page_html=raw.outer_html,
            media_resolution=resolution,
        )
        save_source_to_database(connection, source)
        logger.info("Saved %s from post %s", source.meme_id, post_id)
        return True
