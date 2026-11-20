"""Inspect the pipeline DB: tables, 9gag rows per table. Read-only."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "metadata" / "sqlite" / "meme_engine.db"


def main() -> int:
    conn = sqlite3.connect(DB)
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    print(f"tables: {tables}")
    for t in tables:
        cols = [c[1] for c in conn.execute(f"PRAGMA table_info({t})")]
        n9 = 0
        rows = []
        if "meme_id" in cols:
            if "source_platform" in cols:
                rows = list(conn.execute(
                    f"SELECT meme_id, source_platform FROM {t} WHERE source_platform='9gag'"
                ))
            else:
                rows = list(conn.execute(f"SELECT meme_id FROM {t} WHERE meme_id LIKE '9gag_%'"))
            n9 = len(rows)
        total = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"\n{t}: {total} rows ({n9} from 9gag)")
        for r in rows:
            print("   ", r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
