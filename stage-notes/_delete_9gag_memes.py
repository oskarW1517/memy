"""Delete all 9gag memes (the icon-scraped batch) from DB + media folder.

Usage: python stage-notes/_delete_9gag_memes.py [--keep-media]
Deletes rows in memes, meme_pipeline_state, embedding_tasks, meme_vectors
and the downloaded image files under data/media/images/9gag/.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    from modules.database.config import DatabaseConfig
    from modules.database.connection import Database

    db_path = ROOT / "data" / "metadata" / "sqlite" / "meme_engine.db"
    config = DatabaseConfig(
        db_path=db_path,
        clip_embedding_dimensions=512,
        vector_backend="sqlite-vec",
        sqlite_vss_extension_path=None,
    )
    db = Database(config)
    conn = db.connection

    ids = [r[0] for r in conn.execute(
        "SELECT meme_id FROM memes WHERE source_platform='9gag'"
    )]
    print(f"deleting {len(ids)} 9gag memes: {ids}")

    with db.transaction() as tx:
        for table in ("memes", "meme_pipeline_state", "embedding_tasks", "meme_vectors"):
            n = tx.execute(
                f"DELETE FROM {table} WHERE meme_id IN ({','.join('?' * len(ids))})", ids
            ).rowcount
            print(f"  {table}: removed {n}")

    media_dir = ROOT / "data" / "media" / "images" / "9gag"
    if "--keep-media" not in sys.argv:
        for p in sorted(media_dir.glob("*.jpg")) + sorted(media_dir.glob("*.mp4")):
            print(f"  file: removed {p.name}")
            p.unlink()

    db.close()
    remaining = sqlite3_count(db_path)
    print(f"remaining memes in DB: {remaining}")
    return 0


def sqlite3_count(db_path: Path) -> int:
    import sqlite3
    c = sqlite3.connect(db_path)
    try:
        return c.execute("SELECT COUNT(*) FROM memes").fetchone()[0]
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
