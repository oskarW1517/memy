from __future__ import annotations

import json
from typing import Any

from modules.database.config import load_database_config
from modules.database.pipeline import PipelineStage

def _db_exists() -> bool:
    return load_database_config().db_path.is_file()

_STAGE_ORDER = tuple(stage.value for stage in PipelineStage)

_DUPLICATE_ORDER = ("unique", "exact_duplicate", "variant", "needs_review")

def get_overview() -> dict[str, Any]:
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
        nsfw = conn.execute(
            "SELECT COUNT(*) AS c FROM memes WHERE nsfw_flag = 1"
        ).fetchone()["c"]
        pending_reviews = conn.execute(
            """
            SELECT COUNT(*) AS c FROM memes
            WHERE human_review_required = 1 OR duplicate_status = 'needs_review'
            """
        ).fetchone()["c"]
        duplicate_queue = conn.execute(
            "SELECT COUNT(*) AS c FROM memes WHERE duplicate_status <> 'unique'"
        ).fetchone()["c"]
        languages: dict[str, int] = {"pl": 0, "en": 0, "other": 0, "unknown": 0}
        for row in conn.execute(
            "SELECT detected_language, COUNT(*) AS c FROM memes GROUP BY detected_language"
        ):
            key = (
                row["detected_language"]
                if row["detected_language"] in ("pl", "en")
                else ("other" if row["detected_language"] else "unknown")
            )
            languages[key] += row["c"]
        flag_counts = {f: 0 for f in ("nsfw", "racist", "antisemitism", "anime", "furry")}
        for row in conn.execute(
            "SELECT content_flags FROM memes WHERE content_flags IS NOT NULL"
        ):
            try:
                flags = json.loads(row["content_flags"]) or []
            except (TypeError, ValueError):
                continue
            if isinstance(flags, list):
                for flag in flags:
                    if flag in flag_counts:
                        flag_counts[flag] += 1
    finally:
        db.close()

    return {
        "initialized": True,
        "total_memes": total_memes,
        "stages": [(s, stages.get(s, 0)) for s in _STAGE_ORDER],
        "pending_embedding_tasks": pending,
        "duplicate_status": [
            (d, dupes.get(d, 0)) for d in _DUPLICATE_ORDER
        ],
        "review_queue": dupes.get("needs_review", 0),
        "pending_reviews": pending_reviews,
        "duplicate_queue": duplicate_queue,
        "collections": collections,
        "nsfw": nsfw,
        "languages": list(languages.items()),
        "content_flags": list(flag_counts.items()),
        "platforms": sorted(platforms.items()),
    }

_QUEUE_ROW_LIMIT = 25

# needs_review first, then variants, then known exact duplicates.
_DUPLICATE_QUEUE_ORDER = (
    "CASE duplicate_status "
    "WHEN 'needs_review' THEN 0 "
    "WHEN 'variant' THEN 1 "
    "ELSE 2 END"
)

_QUEUE_COLUMNS = """
    meme_id, source_platform, duplicate_status, human_review_required,
    download_timestamp, nsfw_flag, media_type, ocr_text, caption_text,
    sanitized_file_path, local_file_path
"""

def get_duplicate_queue(limit: int = _QUEUE_ROW_LIMIT) -> list[dict[str, Any]]:
    """Duplicate queue (PRD Component F): every non-unique meme, most actionable first."""
    if not _db_exists():
        return []

    from modules.database.connection import Database

    db = Database()
    try:
        rows = db.connection.execute(
            f"""
            SELECT {_QUEUE_COLUMNS}
            FROM memes
            WHERE duplicate_status <> 'unique'
            ORDER BY {_DUPLICATE_QUEUE_ORDER},
                     COALESCE(download_timestamp, '') DESC,
                     meme_id ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]

def get_pending_reviews(limit: int = _QUEUE_ROW_LIMIT) -> list[dict[str, Any]]:
    """Pending reviews (PRD Component F): human review flag (Block 8 hook) + needs_review."""
    if not _db_exists():
        return []

    from modules.database.connection import Database

    db = Database()
    try:
        rows = db.connection.execute(
            f"""
            SELECT {_QUEUE_COLUMNS}
            FROM memes
            WHERE human_review_required = 1 OR duplicate_status = 'needs_review'
            ORDER BY human_review_required DESC,
                     COALESCE(download_timestamp, '') DESC,
                     meme_id ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]

def get_alerts(limit: int = _QUEUE_ROW_LIMIT) -> dict[str, Any]:
    """Alerts (PRD Component F): pipeline failures and embedding task errors."""
    if not _db_exists():
        return {"available": False}

    from modules.database.connection import Database

    db = Database()
    try:
        conn = db.connection
        pipeline_total = conn.execute(
            """
            SELECT COUNT(*) AS c FROM meme_pipeline_state
            WHERE failure_reason IS NOT NULL AND failure_reason <> ''
            """
        ).fetchone()["c"]
        pipeline_rows = conn.execute(
            """
            SELECT ps.meme_id, ps.stage, ps.failure_reason, ps.retryable,
                   ps.stage_updated_at, m.source_platform
            FROM meme_pipeline_state ps
            LEFT JOIN memes m ON m.meme_id = ps.meme_id
            WHERE ps.failure_reason IS NOT NULL AND ps.failure_reason <> ''
            ORDER BY ps.stage_updated_at DESC, ps.meme_id ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        embedding_total = conn.execute(
            """
            SELECT COUNT(*) AS c FROM embedding_tasks
            WHERE status IN ('failed', 'cancelled')
               OR (last_error IS NOT NULL AND last_error <> '')
            """
        ).fetchone()["c"]
        embedding_rows = conn.execute(
            """
            SELECT task_id, meme_id, status, retry_count, attempt_count,
                   max_attempts, last_error
            FROM embedding_tasks
            WHERE status IN ('failed', 'cancelled')
               OR (last_error IS NOT NULL AND last_error <> '')
            ORDER BY COALESCE(started_at, created_at) DESC, task_id ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    finally:
        db.close()

    return {
        "available": True,
        "total": pipeline_total + embedding_total,
        "pipeline_failures": {
            "total": pipeline_total,
            "rows": [dict(row) for row in pipeline_rows],
        },
        "embedding_failures": {
            "total": embedding_total,
            "rows": [dict(row) for row in embedding_rows],
        },
    }

def list_memes(limit: int = 50) -> list[dict[str, Any]]:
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
                   m.author_username, m.likes_count, m.comments_count,
                   m.tags, m.categories, m.nsfw_flag, m.content_flags,
                   m.media_type,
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

    results = []
    for row in rows:
        item = dict(row)
        for key in ("tags", "categories", "content_flags"):
            raw = item.get(key)
            if raw:
                try:
                    item[key] = json.loads(raw)
                except (TypeError, ValueError):
                    item[key] = []
            else:
                item[key] = []
        results.append(item)
    return results

def get_meme(meme_id: str) -> dict[str, Any] | None:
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
    candidates = [meme.get("sanitized_file_path"), meme.get("local_file_path")]
    return [c for c in candidates if c]
