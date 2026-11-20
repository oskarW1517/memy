"""Show where data-entry-id sits relative to <article> and <img> in 9gag HTML."""

from __future__ import annotations

import gzip
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    snap = ROOT / "data" / "scrape_snapshots" / "9gag" / "9gag_gQ379W" / "page.html.gz"
    html = gzip.open(snap, "rt", encoding="utf-8", errors="replace").read()

    # Find the first <article ...> block and print a compact tag outline.
    m = re.search(r"<article\b[^>]*>", html)
    if not m:
        print("no <article> found")
        return 1
    start = m.start()
    depth = 0
    i = start
    tags = []
    for tm in re.finditer(r"</?([a-zA-Z][a-zA-Z0-9]*)\b[^>]*>", html[start:]):
        tag = tm.group(1).lower()
        if tm.group(0).startswith("</"):
            depth -= 1
            if depth < 0:
                break
        else:
            tags.append("  " * depth + tm.group(0)[:90])
            if not tm.group(0).endswith("/>"):
                depth += 1
    print("\n".join(tags[:40]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
