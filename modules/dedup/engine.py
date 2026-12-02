from __future__ import annotations

import sqlite3

from modules.database.embedding_repository import EmbeddingRepository
from modules.database.meme_repository import MemeRepository
from modules.database.pipeline import PipelineStage

EXACT_COSINE_MIN = 0.95
VARIANT_COSINE_MIN = 0.875
REVIEW_COSINE_MIN = 0.775

_EPS = 1e-9

def classify_distance(distance: float) -> str | None:
    cos_sim = 1.0 - (distance * distance) / 2.0
    if cos_sim + _EPS >= EXACT_COSINE_MIN:
        return "exact_duplicate"
    if cos_sim + _EPS >= VARIANT_COSINE_MIN:
        return "variant"
    if cos_sim + _EPS >= REVIEW_COSINE_MIN:
        return "needs_review"
    return None

def _order_key(row) -> tuple[str, str]:
    ts = row["download_timestamp"] or ""
    return (str(ts), str(row["meme_id"]))

def run_duplicate_scan(
    connection: sqlite3.Connection,
    vector_repo: EmbeddingRepository,
    meme_repo: MemeRepository,
    *,
    platform: str | None = None,
) -> dict[str, int]:
    sql = """
        SELECT m.meme_id, m.download_timestamp
        FROM memes m
        JOIN meme_pipeline_state ps ON ps.meme_id = m.meme_id
        WHERE ps.stage = ? AND m.duplicate_status = 'unique'
    """
    params: list[object] = [PipelineStage.EMBEDDING_READY.value]
    if platform:
        sql += " AND m.source_platform = ?"
        params.append(platform)
    sql += " ORDER BY m.download_timestamp ASC, m.meme_id ASC"

    rows = connection.execute(sql, params).fetchall()
    counts = {
        "exact_duplicate": 0,
        "variant": 0,
        "needs_review": 0,
        "unique": 0,
    }

    for row in rows:
        meme_id = str(row["meme_id"])
        vector = vector_repo.get_embedding(meme_id)
        if vector is None:
            counts["unique"] += 1
            continue

        matches = vector_repo.search_similar(
            vector, limit=1, exclude_meme_id=meme_id
        )
        if not matches:
            counts["unique"] += 1
            continue

        status = classify_distance(matches[0].distance)
        if status is None:
            counts["unique"] += 1
            continue

        other = meme_repo.get_meme(str(matches[0].meme_id))
        if other is not None and _order_key(row) < _order_key(other):
            counts["unique"] += 1
            continue

        meme_repo.set_duplicate_status(meme_id, status)
        connection.commit()
        counts[status] += 1

    return counts
