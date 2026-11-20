"""Diagnose 9gag media quality: image sizes + URLs present in feed snapshots.

Usage: python stage-notes/_diag_9gag_media.py
Read-only; safe to run any time.
"""

from __future__ import annotations

import gzip
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    from PIL import Image

    print("== downloaded 9gag media ==")
    for p in sorted((ROOT / "data/media/images/9gag").glob("*")):
        try:
            size = Image.open(p).size
        except Exception as exc:  # noqa: BLE001
            size = f"unreadable ({exc})"
        print(f"{p.name}: {p.stat().st_size} bytes, {size}")

    print()
    print("== image URLs inside feed snapshot HTML ==")
    for snap in sorted((ROOT / "data/scrape_snapshots/9gag").iterdir()):
        html_path = snap / "page.html.gz"
        if not html_path.is_file():
            continue
        html = gzip.open(html_path, "rt", encoding="utf-8", errors="replace").read()
        urls = sorted(set(re.findall(r"https?://[^\"'\s]+?\.(?:jpg|jpeg|png|webp)", html)))
        print(f"--- {snap.name} ({len(urls)} unique image URLs)")
        for u in urls:
            print("   ", u)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
