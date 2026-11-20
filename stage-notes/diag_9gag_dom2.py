"""One-off DOM diagnostic for 9gag trending feed (authenticated persona-1).

Dumps every img/video inside each <article> card with sizes, so we can pick
the real post-media selector (vs UI icons/avatars) in selectors.py.

Run: venv\\Scripts\\python.exe stage-notes\\diag_9gag_dom2.py
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.browser_manager.chrome_driver import create_chrome_driver  # noqa: E402
from modules.browser_manager.session_mode import BrowserSessionMode  # noqa: E402


def main() -> int:
    driver = create_chrome_driver("persona-1", BrowserSessionMode.AUTHENTICATED)
    try:
        driver.get("https://9gag.com/trending")
        time.sleep(8)
        print("URL:", driver.current_url, flush=True)

        info = driver.execute_script(
            """
            const out = [];
            for (const art of document.querySelectorAll('article')) {
                const card = {
                    article_attrs: Array.from(art.attributes).map(a => a.name + '=' + String(a.value).slice(0, 80)),
                    gag_link: (art.querySelector("a[href*='/gag/']") || {}).href || null,
                    imgs: [],
                    videos: [],
                };
                for (const img of art.querySelectorAll('img')) {
                    card.imgs.push({
                        src: String(img.src).slice(0, 140),
                        w: img.naturalWidth,
                        h: img.naturalHeight,
                        cls: String(img.className).slice(0, 80),
                        parent_cls: String(img.parentElement ? img.parentElement.className : '').slice(0, 80),
                    });
                }
                for (const vid of art.querySelectorAll('video')) {
                    card.videos.push({
                        src: String(vid.src).slice(0, 140),
                        sources: Array.from(vid.querySelectorAll('source')).map(s => s.src).map(String).slice(0, 3),
                    });
                }
                out.push(card);
            }
            return out;
            """
        )

        for i, card in enumerate(info):
            print(f"=== ARTICLE {i} ===", flush=True)
            print("attrs:", card["article_attrs"], flush=True)
            print("gag_link:", card["gag_link"], flush=True)
            for img in card["imgs"]:
                print(
                    f"  IMG {img['w']}x{img['h']} cls={img['cls']!r} "
                    f"parent={img['parent_cls']!r}\n      src={img['src']}",
                    flush=True,
                )
            for vid in card["videos"]:
                print(f"  VIDEO src={vid['src']} sources={vid['sources']}", flush=True)
    finally:
        driver.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
