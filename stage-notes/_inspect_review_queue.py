"""Inspect the needs_review queue: show each pending meme + closest twin.

Usage: python stage-notes/_inspect_review_queue.py
Read-only; safe to run any time.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.database.connection import Database  # noqa: E402
from modules.database.embedding_repository import EmbeddingRepository  # noqa: E402


def main() -> int:
    db = Database()
    repo = EmbeddingRepository(db.connection, db.vector_extension)

    rows = db.connection.execute(
        """
        SELECT meme_id, source_platform, caption_text, sanitized_file_path, local_file_path,
               download_timestamp
        FROM memes
        WHERE duplicate_status = 'needs_review'
        ORDER BY download_timestamp
        """
    ).fetchall()

    if not rows:
        print("No memes are waiting for human review.")
        db.close()
        return 0

    for row in rows:
        meme_id = str(row["meme_id"])
        emb = repo.get_embedding(meme_id)
        twin_line = "no stored vector"
        if emb is not None:
            hits = repo.search_similar(emb, limit=1, exclude_meme_id=meme_id)
            if hits:
                hit = hits[0]
                cos_sim = 1.0 - (hit.distance * hit.distance) / 2.0
                twin = db.connection.execute(
                    "SELECT meme_id, caption_text, sanitized_file_path FROM memes WHERE meme_id = ?",
                    (hit.meme_id,),
                ).fetchone()
                twin_line = (
                    f"twin={hit.meme_id} cos_sim={cos_sim:.4f} "
                    f"caption={twin['caption_text']!r} path={twin['sanitized_file_path']}"
                )
        print(f"- {meme_id} [{row['source_platform']}] caption={row['caption_text']!r}")
        print(f"    path={row['sanitized_file_path']}")
        print(f"    {twin_line}")

    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
