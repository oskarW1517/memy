"""One-off DOM diagnostic for 9gag trending feed (authenticated persona-1).

Run: venv\\Scripts\\python.exe stage-notes\\diag_9gag_dom.py
Prints selector counts + samples so we can fix modules/scraper/ninegag/selectors.py.
"""

import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from selenium.webdriver.common.by import By  # noqa: E402

from modules.browser_manager.chrome_driver import create_chrome_driver  # noqa: E402
from modules.browser_manager.session_mode import BrowserSessionMode  # noqa: E402


def main() -> int:
    driver = create_chrome_driver("persona-1", BrowserSessionMode.AUTHENTICATED)
    try:
        driver.get("https://9gag.com/trending")
        time.sleep(8)
        print("URL:", driver.current_url, flush=True)
        print("TITLE:", driver.title, flush=True)

        probes = (
            "article",
            "div[data-entry-id]",
            "article[data-entry-id]",
            "[data-testid]",
            "a[href*='/gag/']",
            ".post",
            "img[src*='9gag']",
            "picture img",
        )
        for css in probes:
            try:
                n = len(driver.find_elements(By.CSS_SELECTOR, css))
            except Exception as exc:  # noqa: BLE001
                n = f"ERR {exc}"
            print(f"COUNT {css}: {n}", flush=True)

        testids = driver.execute_script(
            "return Array.from(document.querySelectorAll('[data-testid]'))"
            ".slice(0, 60).map(e => e.getAttribute('data-testid'));"
        )
        print("TESTIDS:", dict(Counter(testids)), flush=True)

        gags = driver.execute_script(
            "return Array.from(document.querySelectorAll(\"a[href*='/gag/']\"))"
            ".slice(0, 10).map(a => a.getAttribute('href'));"
        )
        print("GAG_LINKS:", gags, flush=True)

        body_text = driver.execute_script(
            "return document.body ? document.body.innerText.slice(0, 600) : ''"
        )
        print("BODY_TEXT_SAMPLE:", flush=True)
        print(body_text, flush=True)
    finally:
        driver.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
