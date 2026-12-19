from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING
from urllib.parse import urljoin

from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException
from selenium.webdriver.common.by import By

from modules.browser_manager.humanize import random_sleep
from modules.scraper.ninegag import selectors as S

logger = logging.getLogger(__name__)



MAX_STALE_RETRIES = 3

if TYPE_CHECKING:
    from selenium.webdriver.remote.webdriver import WebDriver
    from selenium.webdriver.remote.webelement import WebElement

_GAG_ID_RE = re.compile(r"/gag/([A-Za-z0-9]+)")
_DIGITS_RE = re.compile(r"\d+")
_JSONLD_AUTHOR_RE = re.compile(
    r'"author"\s*:\s*\{[^{}]*?"name"\s*:\s*"([^"]+)"'
)

@dataclass
class RawFeedItem:
    post_id: str
    source_url: str | None

@dataclass
class RawPostData:
    post_id: str
    source_url: str
    media_url: str
    media_type: str
    title: str | None
    author_username: str | None
    likes_count: int | None
    comments_count: int | None
    platform_tags: list[str]
    outer_html: str

def feed_url_for_mode(mode: str) -> str:
    key = mode.strip().lower().replace("-", "_")
    return S.FEED_URLS.get(key, S.FEED_URLS["trending"])

def _first_text(element: WebElement, css_list: tuple[str, ...]) -> str | None:
    for css in css_list:
        try:
            children = element.find_elements(By.CSS_SELECTOR, css)
        except NoSuchElementException:
            continue
        for child in children:
            text = (child.text or child.get_attribute("textContent") or "").strip()
            if text:
                return text
    return None

def _parse_count(text: str | None) -> int | None:
    if not text:
        return None
    match = _DIGITS_RE.search(text.replace(",", ""))
    return int(match.group()) if match else None

def _extract_post_id(element: WebElement) -> str | None:
    attr = element.get_attribute(S.POST_ID_ATTR)
    if attr:
        return str(attr).strip()
    for css in S.POST_LINK_SELECTORS:
        try:
            link = element.find_element(By.CSS_SELECTOR, css)
            href = link.get_attribute("href") or ""
            match = _GAG_ID_RE.search(href)
            if match:
                return match.group(1)
        except NoSuchElementException:
            continue
    return None

def discover_feed_items(driver: WebDriver) -> list[RawFeedItem]:
    items: list[RawFeedItem] = []
    seen: set[str] = set()

    for css in S.FEED_POST_ROOT_SELECTORS:
        try:
            elements = driver.find_elements(By.CSS_SELECTOR, css)
        except Exception:
            elements = []

        for element in elements:
            try:
                post_id = _extract_post_id(element)
                if not post_id or post_id in seen:
                    continue
                seen.add(post_id)
                source_url = None
                for link_css in S.POST_LINK_SELECTORS:
                    try:
                        href = element.find_element(
                            By.CSS_SELECTOR, link_css
                        ).get_attribute("href")
                        if href:
                            source_url = urljoin("https://9gag.com", href)
                            break
                    except NoSuchElementException:
                        continue
                items.append(RawFeedItem(post_id=post_id, source_url=source_url))
            except StaleElementReferenceException:
                continue
        if items:
            break

    return items

def find_post_element(driver: WebDriver, post_id: str) -> WebElement | None:
    css = S.POST_BY_ID_TEMPLATE.format(post_id=post_id)
    try:
        return driver.find_element(By.CSS_SELECTOR, css)
    except NoSuchElementException:
        for root_css in S.FEED_POST_ROOT_SELECTORS:
            for element in driver.find_elements(By.CSS_SELECTOR, root_css):
                try:
                    if _extract_post_id(element) == post_id:
                        return element
                except StaleElementReferenceException:
                    continue
    return None

def fetch_post_author(driver: WebDriver, post_url: str) -> str | None:
    try:
        driver.get(post_url)
        random_sleep()
        match = _JSONLD_AUTHOR_RE.search(driver.page_source or "")
        if match:
            return match.group(1)
    except Exception:
        pass
    try:
        driver.back()
    except Exception:
        pass
    return None

def extract_post(
    driver: WebDriver,
    post_id: str,
    _stale_attempts: int = 0,
) -> RawPostData | None:
    element = find_post_element(driver, post_id)
    if element is None:
        return None

    try:
        source_url = f"https://9gag.com/gag/{post_id}"
        for link_css in S.POST_LINK_SELECTORS:
            try:
                href = element.find_element(By.CSS_SELECTOR, link_css).get_attribute(
                    "href"
                )
                if href:
                    source_url = urljoin("https://9gag.com", href)
                    break
            except NoSuchElementException:
                continue

        media_url = ""
        media_type = "image"
        candidates: list[str] = []
        for img_css in S.POST_MEDIA_IMAGE_SELECTORS:
            try:
                imgs = element.find_elements(By.CSS_SELECTOR, img_css)
            except NoSuchElementException:
                continue
            for img in imgs:
                src = (
                    img.get_attribute("data-src") or img.get_attribute("src") or ""
                ).strip()
                if src and "avatar" not in src.lower():
                    candidates.append(src)

        def _thumb_rank(url: str) -> int:
            lower = url.lower()
            return 1 if ("thumbnail" in lower or "100x100" in lower) else 0

        if candidates:
            media_url = min(candidates, key=_thumb_rank)

        if not media_url:
            for vid_css in S.POST_MEDIA_VIDEO_SELECTORS:
                try:
                    vid = element.find_element(By.CSS_SELECTOR, vid_css)
                    src = vid.get_attribute("src")
                    if src:
                        media_url = src
                        media_type = "video"
                        break
                except NoSuchElementException:
                    continue

        if not media_url:
            return None

        title = _first_text(element, S.POST_TITLE_SELECTORS)
        author = _first_text(element, S.POST_AUTHOR_SELECTORS)
        likes = _parse_count(_first_text(element, S.POST_UPVOTE_SELECTORS))
        comments = _parse_count(_first_text(element, S.POST_COMMENT_SELECTORS))

        tags: list[str] = []
        for tag_css in S.POST_TAG_SELECTORS:
            for tag_el in element.find_elements(By.CSS_SELECTOR, tag_css):
                try:
                    tag_text = (tag_el.text or "").strip()
                    if tag_text:
                        tags.append(tag_text)
                except StaleElementReferenceException:
                    continue
        for interest_el in element.find_elements(
            By.CSS_SELECTOR, S.POST_INTEREST_SELECTORS[0]
        ):
            try:
                interest_text = (interest_el.text or "").strip()
                if interest_text and interest_text not in tags:
                    tags.append(interest_text)
            except StaleElementReferenceException:
                continue

        outer_html = element.get_attribute("outerHTML") or ""

        return RawPostData(
            post_id=post_id,
            source_url=source_url,
            media_url=media_url,
            media_type=media_type,
            title=title,
            author_username=author,
            likes_count=likes,
            comments_count=comments,
            platform_tags=tags,
            outer_html=outer_html,
        )
    except StaleElementReferenceException:




        if _stale_attempts + 1 >= MAX_STALE_RETRIES:
            logger.warning(
                "Giving up on post %s after %d stale-element retries",
                post_id,
                MAX_STALE_RETRIES,
            )
            return None
        random_sleep()
        return extract_post(driver, post_id, _stale_attempts=_stale_attempts + 1)
