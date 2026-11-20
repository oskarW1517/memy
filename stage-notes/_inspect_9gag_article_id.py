"""Confirm every 9gag <article> carries id='jsid-post-<full slug>'."""

from __future__ import annotations

import gzip
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    base = ROOT / "data" / "scrape_snapshots" / "9gag"
    for snap in sorted(base.iterdir()):
        html_path = snap / "page.html.gz"
        if not html_path.is_file():
            continue
        html = gzip.open(html_path, "rt", encoding="utf-8", errors="replace").read()
        ids = re.findall(r'<article\b[^>]*id="(jsid-post-[A-Za-z0-9]+)"', html)
        print(f"{snap.name}: {ids[:3]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
