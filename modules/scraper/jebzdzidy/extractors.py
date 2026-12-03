from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING
from urllib.parse import urljoin

from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.common.by import By

from modules.browser_manager.humanize import random_sleep
from modules.scraper.extraction.two_stage import FeedPostRef, PostPageExtraction
from modules.scraper.jebzdzidy import selectors as S
from modules.scraper.jebzdzidy.media_resolver import is_jbzd_media_url, pick_best_media_url

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver
    from selenium.webdriver.remote.webelement import WebElement

_OBR_ID_RE = re.compile(r"/obr/(\d+)")
_DIGITS_RE = re.compile(r"\d+")
_RELATIVE_TIME_RE = re.compile(r"(\d+)\s*(min|godz|minut|dni|tyg)", re.IGNORECASE)

def feed_url_for_mode(mode: str) -> str:
    key = mode.strip().lower().replace("-", "_")
    return S.FEED_URLS.get(key, S.FEED_URLS["home"])

def _parse_post_id_from_href(href: str) -> str | None:
    match = _OBR_ID_RE.search(href)
    return match.group(1) if match else None

def _absolute_url(path: str) -> str:
    return urljoin(S.CANONICAL_ORIGIN, path)

def _parse_count(text: str | None) -> int | None:
    if not text:
        return None
    match = _DIGITS_RE.search(text.replace(",", "").replace(" ", ""))
    return int(match.group()) if match else None

def _text_contains_markers(text: str, markers: tuple[str, ...]) -> bool:
    lower = text.lower()
    return any(m in lower for m in markers)


def _extract_author(driver: WebDriver) -> str | None:
    """Best-effort author extraction.

    jbzd.com.pl markup changes often; try dedicated selectors first, then
    generic meta tags and JSON-LD which are more stable across redesigns.
    """
    author = _first_text(driver, S.POST_AUTHOR_SELECTORS)
    if author:
        return author

    for attr, name in (("name", "author"), ("property", "article:author")):
        try:
            el = driver.find_element(By.CSS_SELECTOR, f"meta[{attr}='{name}']")
            content = (el.get_attribute("content") or "").strip()
            if content:
                return content.split("/")[-1].strip() or None
        except NoSuchElementException:
            continue

    try:
        for script in driver.find_elements(
            By.CSS_SELECTOR, "script[type='application/ld+json']"
        ):
            raw = (script.get_attribute("textContent") or "").strip()
            if not raw:
                continue
            data = json.loads(raw)
            items = data if isinstance(data, list) else [data]
            for item in items:
                if not isinstance(item, dict):
                    continue
                author_value = item.get("author")
                if isinstance(author_value, dict) and author_value.get("name"):
                    return str(author_value["name"]).strip()
                if isinstance(author_value, str) and author_value.strip():
                    return author_value.strip()
    except (ValueError, StaleElementReferenceException):
        pass

    return None

def discover_feed_posts(driver: WebDriver) -> list[FeedPostRef]:
    refs: list[FeedPostRef] = []
    seen: set[str] = set()

    for article_css in S.FEED_ARTICLE_SELECTORS:
        articles = driver.find_elements(By.CSS_SELECTOR, article_css)
        for article in articles:
            try:
                text = (article.text or "")[:500]
                if _text_contains_markers(text, S.FEED_LOGIN_WALL_MARKERS):
                    continue

                permalink: str | None = None
                post_id: str | None = None
                for link_css in S.FEED_POST_LINK_SELECTORS:
                    for link in article.find_elements(By.CSS_SELECTOR, link_css):
                        href = link.get_attribute("href") or ""
                        pid = _parse_post_id_from_href(href)
                        if pid:
                            post_id = pid
                            permalink = _absolute_url(href)
                            break
                    if post_id:
                        break

                if not post_id or post_id in seen:
                    continue
                seen.add(post_id)

                card_html = article.get_attribute("outerHTML") or ""
                refs.append(
                    FeedPostRef(
                        post_id=post_id,
                        permalink=permalink,
                        feed_card_html=card_html,
                    )
                )
            except StaleElementReferenceException:
                continue
        if refs:
            break

    return refs

def try_expand_collapsed_in_article(driver: WebDriver, article: WebElement) -> bool:
    try:
        text = (article.text or "").lower()
        if not _text_contains_markers(text, S.FEED_COLLAPSED_TEXT_MARKERS):
            return False
        for css in S.FEED_EXPAND_SELECTORS:
            for btn in article.find_elements(By.CSS_SELECTOR, css):
                try:
                    btn.click()
                    random_sleep()
                    return True
                except Exception:
                    continue
        return False
    except StaleElementReferenceException:
        return False

def extract_post_page(
    driver: WebDriver,
    ref: FeedPostRef,
    *,
    post_visit_hook=None,
) -> PostPageExtraction | None:
    """Extract data from a post page.

    ``post_visit_hook`` is an optional callable invoked while the driver is
    still on the post page (after extraction). Used for human-like behavior
    such as scrolling through comments before leaving the page. Hook errors
    are swallowed so they can never break extraction.
    """
    if not ref.permalink:
        return None

    original_url = driver.current_url
    try:
        driver.get(ref.permalink)
        random_sleep()

        page_text = (driver.find_element(By.TAG_NAME, "body").text or "")[:800]
        if _text_contains_markers(page_text, S.FEED_LOGIN_WALL_MARKERS):
            return PostPageExtraction(
                post_id=ref.post_id,
                canonical_permalink=ref.permalink,
                page_html=driver.page_source,
                expand_click_required=False,
            )

        expand_required = _text_contains_markers(
            page_text, S.FEED_COLLAPSED_TEXT_MARKERS
        )
        if expand_required:
            for css in S.FEED_EXPAND_SELECTORS:
                for btn in driver.find_elements(By.CSS_SELECTOR, css):
                    try:
                        btn.click()
                        random_sleep()
                        expand_required = True
                        break
                    except Exception:
                        continue

        media_candidates: list[str] = []
        media_type = "image"

        for css in S.POST_PAGE_VIDEO_SELECTORS:
            for el in driver.find_elements(By.CSS_SELECTOR, css):
                src = el.get_attribute("src")
                if src and is_jbzd_media_url(src):
                    media_candidates.append(src)
                    media_type = "video"

        for css in S.POST_PAGE_MEDIA_IMAGE_SELECTORS:
            for img in driver.find_elements(By.CSS_SELECTOR, css):
                src = img.get_attribute("src") or img.get_attribute("data-src")
                if src and is_jbzd_media_url(src):
                    media_candidates.append(src)

        media_url = pick_best_media_url(media_candidates)

        title = _first_text(driver, S.POST_TITLE_SELECTORS)
        author = _extract_author(driver)
        likes = _parse_count(_first_text(driver, S.POST_PLUS_SELECTORS))
        comments = _parse_count(_first_text(driver, S.POST_COMMENT_SELECTORS))
        posted_at = _parse_post_time(driver)
        categories = _extract_categories(driver)

        tags: list[str] = []
        for css in S.POST_TAG_SELECTORS:
            for tag_el in driver.find_elements(By.CSS_SELECTOR, css):
                try:
                    t = (tag_el.text or "").strip()
                    if t:
                        tags.append(t.lstrip("#"))
                except StaleElementReferenceException:
                    continue

        if post_visit_hook is not None:
            try:
                post_visit_hook(driver)
            except Exception:  # noqa: BLE001 - human behavior must never break extraction
                pass

        canonical = driver.current_url
        return PostPageExtraction(
            post_id=ref.post_id,
            canonical_permalink=canonical,
            media_url=media_url,
            media_type=media_type if media_url else None,
            title=title,
            author_username=author,
            likes_count=likes,
            comments_count=comments,
            posted_at=posted_at,
            categories=categories,
            platform_tags=tags,
            page_html=driver.page_source,
            expand_click_required=expand_required,
        )
    except TimeoutException:
        return None
    finally:
        if original_url and original_url != ref.permalink:
            try:
                driver.get(original_url)
            except Exception:
                pass

def _first_text(driver: WebDriver, css_list: tuple[str, ...]) -> str | None:
    for css in css_list:
        try:
            el = driver.find_element(By.CSS_SELECTOR, css)
            text = (el.text or el.get_attribute("textContent") or "").strip()
            if text:
                return text
        except NoSuchElementException:
            continue
    return None

def _parse_post_time(driver: WebDriver) -> str | None:
    for css in S.POST_TIME_SELECTORS:
        try:
            el = driver.find_element(By.CSS_SELECTOR, css)
        except NoSuchElementException:
            continue

        raw_date = (el.get_attribute("data-date") or "").strip()
        if raw_date:
            try:
                return datetime.strptime(raw_date, "%Y-%m-%d %H:%M:%S").isoformat()
            except ValueError:
                pass

        text = (el.text or "").strip().lower()
        match = _RELATIVE_TIME_RE.search(text)
        if match:
            amount = int(match.group(1))
            unit = match.group(2).lower()
            delta = {
                "min": timedelta(minutes=amount),
                "minut": timedelta(minutes=amount),
                "godz": timedelta(hours=amount),
                "dni": timedelta(days=amount),
                "tyg": timedelta(weeks=amount),
            }[unit]
            return (datetime.now(timezone.utc) - delta).replace(
                microsecond=0
            ).isoformat()
        if text.startswith("wczoraj"):
            return (datetime.now(timezone.utc) - timedelta(days=1)).replace(
                hour=12, minute=0, second=0, microsecond=0
            ).isoformat()
    return None

def _extract_categories(driver: WebDriver) -> list[str]:
    categories: list[str] = []
    for css in S.POST_CATEGORY_SELECTORS:
        for el in driver.find_elements(By.CSS_SELECTOR, css):
            try:
                name = (el.text or "").strip()
                if name and name not in categories:
                    categories.append(name)
            except StaleElementReferenceException:
                continue
    return categories
