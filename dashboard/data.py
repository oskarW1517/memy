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
        "collections": collections,
        "nsfw": nsfw,
        "platforms": sorted(platforms.items()),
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
                   m.tags, m.categories, m.nsfw_flag,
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
        for key in ("tags", "categories"):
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
