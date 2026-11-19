"""Interactive duplicate review (PRD Component E human-review menu).

Walks every ``needs_review`` meme, shows its closest stored twin, and lets
the operator choose:

    1. Exact duplicate   -> newer twin marked ``exact_duplicate``
    2. Variant           -> newer twin marked ``variant``
    3. Unique            -> newer twin marked ``unique``
    4. Create collection -> both twins assigned to a new collection and the
                            newer twin marked ``variant`` (related, not an
                            exact duplicate) so the queue stays resolved

Decisions are applied to the **newer** twin only — the older one keeps its
status as the clean reference, consistent with the Block 7 dedupe engine.
The flow is idempotent: a resolved meme no longer appears in the queue.
"""

from __future__ import annotations

import enum
import sqlite3
from collections.abc import Callable

from modules.database.collection_repository import CollectionRepository
from modules.database.embedding_repository import EmbeddingRepository
from modules.database.meme_repository import MemeRepository


class ReviewDecision(enum.StrEnum):
    EXACT_DUPLICATE = "exact_duplicate"
    VARIANT = "variant"
    UNIQUE = "unique"
    CREATE_COLLECTION = "create_collection"


_DECISION_MENU = (
    "Choose:",
    "  1. Exact duplicate",
    "  2. Variant",
    "  3. Unique",
    "  4. Create collection",
)


def prompt_review_decision(
    input_func: Callable[[str], str] = input,
) -> ReviewDecision | None:
    """Ask the operator for a review decision (menu above).

    Returns ``None`` on EOF (non-interactive stdin) so the caller can skip
    the pair without changing its status.
    """
    while True:
        print("\n".join(_DECISION_MENU))
        try:
            choice = input_func("Enter choice [1/2/3/4]: ").strip().lower()
        except EOFError:
            return None
        if choice in ("1", "exact"):
            return ReviewDecision.EXACT_DUPLICATE
        if choice in ("2", "variant"):
            return ReviewDecision.VARIANT
        if choice in ("3", "unique"):
            return ReviewDecision.UNIQUE
        if choice in ("4", "collection"):
            return ReviewDecision.CREATE_COLLECTION
        print("Invalid choice. Please enter 1, 2, 3, or 4.")


def _cosine_from_distance(distance: float) -> float:
    """Cosine similarity from Euclidean distance between unit vectors."""
    return 1.0 - (distance * distance) / 2.0


def _split_twin_pair(row_a: sqlite3.Row, row_b: sqlite3.Row):
    """Return ``(older, newer)`` using download_timestamp then meme_id order."""
    key_a = (str(row_a["download_timestamp"] or ""), str(row_a["meme_id"]))
    key_b = (str(row_b["download_timestamp"] or ""), str(row_b["meme_id"]))
    if key_a <= key_b:
        return row_a, row_b
    return row_b, row_a


def _media_path(row: sqlite3.Row) -> str:
    for key in ("sanitized_file_path", "local_file_path"):
        value = row[key]
        if value:
            return str(value)
    return "(no local file)"


def run_duplicate_review(
    connection: sqlite3.Connection,
    vector_repo: EmbeddingRepository,
    meme_repo: MemeRepository,
    collection_repo: CollectionRepository,
    *,
    platform: str | None = None,
    input_func: Callable[[str], str] = input,
) -> dict[str, int]:
    """Interactively resolve every ``needs_review`` meme.

    Returns counts per decision value plus ``skipped`` (no vector / no twin
    found / EOF at the prompt). Commits after each resolved pair.
    """
    sql = "SELECT m.meme_id FROM memes m WHERE m.duplicate_status = 'needs_review'"
    params: list[object] = []
    if platform:
        sql += " AND m.source_platform = ?"
        params.append(platform)
    sql += " ORDER BY m.download_timestamp ASC, m.meme_id ASC"

    rows = connection.execute(sql, params).fetchall()
    counts = {decision.value: 0 for decision in ReviewDecision}
    counts["skipped"] = 0

    if not rows:
        print("No memes are waiting for human review.")
        return counts

    total = len(rows)
    for index, row in enumerate(rows, start=1):
        meme_id = str(row["meme_id"])

        vector = vector_repo.get_embedding(meme_id)
        if vector is None:
            print(f"[{index}/{total}] {meme_id}: no stored vector — skipped.")
            counts["skipped"] += 1
            continue

        matches = vector_repo.search_similar(
            vector, limit=1, exclude_meme_id=meme_id
        )
        if not matches:
            print(f"[{index}/{total}] {meme_id}: no similar twin found — skipped.")
            counts["skipped"] += 1
            continue

        mine = meme_repo.get_meme(meme_id)
        twin = meme_repo.get_meme(str(matches[0].meme_id))
        if mine is None or twin is None:
            print(f"[{index}/{total}] {meme_id}: meme row missing — skipped.")
            counts["skipped"] += 1
            continue

        older, newer = _split_twin_pair(mine, twin)
        cosine = _cosine_from_distance(matches[0].distance)

        print(f"\n[{index}/{total}] Potential meme variant detected.")
        print(
            f"Meme A (older): {_media_path(older)}  "
            f"id={str(older['meme_id'])} ts={older['download_timestamp']}"
        )
        print(
            f"Meme B (newer): {_media_path(newer)}  "
            f"id={str(newer['meme_id'])} ts={newer['download_timestamp']}"
        )
        print(f"Cosine similarity: {cosine:.3f}")

        decision = prompt_review_decision(input_func)
        if decision is None:
            print("Skipped (no interactive terminal). Status unchanged.")
            counts["skipped"] += 1
            continue

        newer_id = str(newer["meme_id"])
        if decision == ReviewDecision.CREATE_COLLECTION:
            try:
                name = input_func("Collection name: ").strip()
            except EOFError:
                name = ""
            if not name:
                name = f"collection-{newer_id}"
            collection_id = collection_repo.create_collection(name)
            meme_repo.set_collection_id(str(older["meme_id"]), collection_id)
            meme_repo.set_collection_id(newer_id, collection_id)
            # Related but not an exact duplicate — keeps the queue resolved.
            meme_repo.set_duplicate_status(newer_id, "variant")
            counts[decision.value] += 1
            print(
                f"Created collection '{name}' ({collection_id}); "
                "both memes assigned."
            )
        else:
            meme_repo.set_duplicate_status(newer_id, decision.value)
            counts[decision.value] += 1
            print(f"Marked {newer_id} as {decision.value}.")

        connection.commit()

    return counts
