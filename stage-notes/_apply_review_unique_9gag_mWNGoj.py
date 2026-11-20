"""Apply the human review decision for meme 9gag_mWNGoj (diagnostic one-shot).

Decision (operator, 2026-11-20): UNIQUE — two different memes that only look
similar in CLIP space. Applied to the newer twin, same semantics as
modules/hitl/review.py (decision hits the meme currently in the queue).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.database.connection import Database  # noqa: E402
from modules.database.meme_repository import MemeRepository  # noqa: E402

MEME_ID = "9gag_mWNGoj"


def main() -> int:
    db = Database()
    repo = MemeRepository(db.connection)
    row = repo.get_meme(MEME_ID)
    if row is None:
        print(f"{MEME_ID} not found")
        db.close()
        return 1
    print(f"before: duplicate_status={row['duplicate_status']}")
    repo.set_duplicate_status(MEME_ID, "unique")
    db.connection.commit()
    after = repo.get_meme(MEME_ID)
    print(f"after:  duplicate_status={after['duplicate_status']}")
    remaining = db.connection.execute(
        "SELECT COUNT(*) AS c FROM memes WHERE duplicate_status = 'needs_review'"
    ).fetchone()
    print(f"needs_review remaining: {remaining['c']}")
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
