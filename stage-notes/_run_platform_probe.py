"""One-off platform research probe (Block 3.5). Not part of production scraper."""

from __future__ import annotations

import json
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

OUT = Path(__file__).with_name("research_raw.json")


def make_driver() -> webdriver.Chrome:
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1440,900")
    options.add_argument("--lang=pl-PL,en-US")
    options.set_capability("goog:loggingPrefs", {"performance": "ALL"})
    return webdriver.Chrome(options=options)


def perf_urls(logs: list) -> list[str]:
    urls: list[str] = []
    for entry in logs:
        try:
            msg = json.loads(entry["message"])["message"]
        except (KeyError, json.JSONDecodeError):
            continue
        if msg.get("method") != "Network.responseReceived":
            continue
        url = msg.get("params", {}).get("response", {}).get("url", "")
        if url:
            urls.append(url)
    return urls


def summarize_dom(driver: webdriver.Chrome) -> dict:
    tag_counts: dict[str, int] = {}
    for el in driver.find_elements(By.CSS_SELECTOR, "*")[:1000]:
        try:
            tag_counts[el.tag_name] = tag_counts.get(el.tag_name, 0) + 1
        except Exception:
            pass

    post_counts = []
    for css in (
        "[data-entry-id]",
        "article",
        ".post",
        ".post-item",
        "[data-id]",
        ".media",
        ".entry",
        "a[href*='/gag/']",
        "a[href*='/obr/']",
    ):
        try:
            n = len(driver.find_elements(By.CSS_SELECTOR, css))
            if n:
                post_counts.append({"selector": css, "count": n})
        except Exception:
            pass

    return {
        "tag_counts_sample": dict(
            sorted(tag_counts.items(), key=lambda x: -x[1])[:12]
        ),
        "post_selector_counts": post_counts,
    }


def probe(name: str, url: str, scrolls: int = 3) -> dict:
    result: dict = {"name": name, "url": url, "errors": []}
    driver = make_driver()
    try:
        driver.get(url)
        time.sleep(5)
        result["title"] = driver.title
        result["final_url"] = driver.current_url
        result["initial_dom"] = summarize_dom(driver)

        heights = [driver.execute_script("return document.body.scrollHeight")]
        for _ in range(scrolls):
            driver.execute_script(
                "window.scrollBy(0, Math.min(800, document.body.scrollHeight));"
            )
            time.sleep(2.5)
            heights.append(driver.execute_script("return document.body.scrollHeight"))
        result["scroll_heights"] = heights
        result["after_scroll_dom"] = summarize_dom(driver)

        imgs = []
        for img in driver.find_elements(By.CSS_SELECTOR, "img")[:50]:
            src = img.get_attribute("src") or img.get_attribute("data-src")
            if src and "avatar" not in src.lower():
                imgs.append(src)
        result["sample_img_src"] = list(dict.fromkeys(imgs))[:15]

        vids = []
        for v in driver.find_elements(By.CSS_SELECTOR, "video, video source"):
            src = v.get_attribute("src")
            if src:
                vids.append(src)
        result["sample_video_src"] = list(dict.fromkeys(vids))[:8]

        logs = driver.get_log("performance")
        urls = perf_urls(logs)
        api_like = [
            u
            for u in urls
            if any(
                x in u.lower()
                for x in ("/v1/", "/api/", "graphql", "jbzd", "9gag.com/v1")
            )
        ]
        cdn_like = [
            u
            for u in urls
            if any(
                x in u.lower()
                for x in ("9cache", "cdn", "cloudfront", "img", "media", "static", "obr")
            )
        ]
        result["network_api_samples"] = list(dict.fromkeys(api_like))[:30]
        result["network_cdn_samples"] = list(dict.fromkeys(cdn_like))[:30]
        result["network_total_logged"] = len(urls)

        body = driver.find_element(By.TAG_NAME, "body").text[:800].lower()
        result["cookie_keywords"] = [
            k
            for k in ("cookie", "consent", "zgadzam", "accept", "privacy", "rodo")
            if k in body
        ]
        result["login_hints"] = len(
            driver.find_elements(
                By.CSS_SELECTOR,
                'a[href*="login"], a[href*="logowanie"], a[href*="signin"]',
            )
        )
        ps = driver.page_source or ""
        result["html_length"] = len(ps)
        result["react_hints"] = {
            "react_in_html": "react" in ps.lower(),
            "next_data": "__NEXT_DATA__" in ps,
            "nuxt": "__NUXT__" in ps,
            "vue": "data-v-" in ps,
        }
    except Exception as exc:
        result["errors"].append(repr(exc))
    finally:
        driver.quit()
    return result


def main() -> None:
    targets = [
        ("9gag_trending", "https://9gag.com/trending"),
        ("9gag_hot", "https://9gag.com/hot"),
        ("jebzdzidy_pl", "https://jebzdzidy.pl/"),
        ("jbzd_home", "https://jbzd.com.pl/"),
        ("jbzd_week", "https://jbzd.com.pl/tydzien"),
    ]
    findings = [probe(n, u) for n, u in targets]
    OUT.write_text(json.dumps(findings, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
