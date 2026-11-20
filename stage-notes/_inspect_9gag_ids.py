"""Show how post ids appear in 9gag feed snapshot HTML (read-only)."""

from __future__ import annotations

import gzip
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    for snap in sorted((ROOT / "data" / "scrape_snapshots" / "9gag").iterdir()):
        html_path = snap / "page.html.gz"
        if not html_path.is_file():
            continue
        html = gzip.open(html_path, "rt", encoding="utf-8", errors="replace").read()
        entry_ids = re.findall(r'data-entry-id=["\']([^"\']+)', html)
        gag_links = sorted(set(re.findall(r'href=["\'](/gag/[A-Za-z0-9]+)', html)))
        print(f"--- {snap.name}")
        print("   data-entry-id values:", entry_ids[:8])
        print("   /gag/ links:", gag_links[:8])
    return 0


if __name__ == "__main__":
    sys.exit(main())
