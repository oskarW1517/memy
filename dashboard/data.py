"""
Read-only data access for the Flask dashboard (Block 9).

The dashboard never writes to the database; it only aggregates and lists what
the pipeline has already produced. Every public function opens a short-lived
``Database`` handle, reads, and closes it in a ``finally`` block — the same
pattern ``launcher.py`` uses — so the dev server stays safe under concurrent
requests (SQLite connections are not shared across threads here).

All functions return plain ``dict``/``list`` payloads that are safe to hand
straight to a Jinja2 template.
"""

from __future__ import annotations

from typing import Any

from modules.database.config import load_database_config
from modules.database.pipeline import PipelineStage


def _db_exists() -> bool:
    """True once ``python launcher.py db init`` has created the file."""
    return load_database_config().db_path.is_file()


# Display order for the pipeline funnel (PRD §7 processing chain).
_STAGE_ORDER = tuple(stage.value for stage in PipelineStage)

# Display order for duplicate classification (schema CHECK constraint set).
_DUPLICATE_ORDER = ("unique", "exact_duplicate", "variant", "needs_review")


def get_overview() -> dict[str, Any]:
    """Aggregate counts for the overview page.

    Mirrors ``launcher.py cmd_status`` so the web UI and the console report
    agree on the numbers. Returns ``{"initialized": False}`` when the database
    file has not been created yet (the template shows a setup hint).
    """
    if not _db_exists():
        return {"initialized": False}

    from modules.database.connection import Database

    db = Database()
    try:
        conn = db.connection
        stages = {
            row["stage"]: row["c"]
            for row in conn.execute(
                "SELECT stage, COUNT(*) AS c FROM meme_pipeline_state GROUP BY stage"
            )
        }
        dupes = {
            row["duplicate_status"]: row["c"]
            for row in conn.execute(
                "SELECT duplicate_status, COUNT(*) AS c FROM memes GROUP BY duplicate_status"
            )
        }
        platforms = {
            (row["source_platform"] or "unknown"): row["c"]
            for row in conn.execute(
                "SELECT source_platform, COUNT(*) AS c FROM memes GROUP BY source_platform"
            )
        }
        total_memes = conn.execute("SELECT COUNT(*) AS c FROM memes").fetchone()["c"]
        pending = conn.execute(
            "SELECT COUNT(*) AS c FROM embedding_tasks WHERE status = 'pending'"
        ).fetchone()["c"]
        collections = conn.execute(
            "SELECT COUNT(*) AS c FROM collections"
        ).fetchone()["c"]
    finally:
        db.close()

    return {
        "initialized": True,
        "total_memes": total_memes,
        # Ordered so the template can render a stable funnel / breakdown.
        "stages": [(s, stages.get(s, 0)) for s in _STAGE_ORDER],
        "pending_embedding_tasks": pending,
        "duplicate_status": [
            (d, dupes.get(d, 0)) for d in _DUPLICATE_ORDER
        ],
        "review_queue": dupes.get("needs_review", 0),
        "collections": collections,
        "platforms": sorted(platforms.items()),
    }


def list_memes(limit: int = 50) -> list[dict[str, Any]]:
    """Return the most recent memes with their display fields (newest first).

    Joins ``meme_pipeline_state`` so each row carries its current stage. An
    empty list is returned when the database has not been initialized yet.
    """
    if not _db_exists():
        return []

    from modules.database.connection import Database

    db = Database()
    try:
        rows = db.connection.execute(
            """
            SELECT m.meme_id, m.source_platform, m.source_url,
                   m.post_timestamp, m.download_timestamp,
                   m.detected_language, m.ocr_text, m.caption_text,
                   m.likes_count, m.comments_count, m.nsfw_flag,
                   m.duplicate_status, m.collection_id,
                   m.sanitized_file_path, m.local_file_path,
                   ps.stage AS pipeline_stage
            FROM memes m
            LEFT JOIN meme_pipeline_state ps ON ps.meme_id = m.meme_id
            ORDER BY COALESCE(m.download_timestamp, '') DESC, m.meme_id ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    finally:
        db.close()

    return [dict(row) for row in rows]


def get_meme(meme_id: str) -> dict[str, Any] | None:
    """Return a single meme with its pipeline state, or ``None`` if unknown."""
    if not _db_exists():
        return None

    from modules.database.connection import Database

    db = Database()
    try:
        row = db.connection.execute(
            """
            SELECT m.*, ps.stage AS pipeline_stage, ps.failure_reason
            FROM memes m
            LEFT JOIN meme_pipeline_state ps ON ps.meme_id = m.meme_id
            WHERE m.meme_id = ?
            """,
            (meme_id,),
        ).fetchone()
    finally:
        db.close()

    return dict(row) if row is not None else None


def media_candidates(meme: dict[str, Any]) -> list[str]:
    """Ordered candidate file paths for a meme's preview.

    Sanitized copies are preferred (EXIF-stripped, validated in Block 5); the
    raw download is the fallback. Empty entries are dropped.
    """
    candidates = [meme.get("sanitized_file_path"), meme.get("local_file_path")]
    return [c for c in candidates if c]
