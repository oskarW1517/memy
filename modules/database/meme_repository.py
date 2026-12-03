from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from modules.database.models import MemeRecord, PipelineState
from modules.database.pipeline import PipelineStage

def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

class MemeRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._conn = connection

    def insert_meme(self, meme: MemeRecord) -> None:
        data = meme.as_db_dict()
        columns = ", ".join(data.keys())
        placeholders = ", ".join(f":{k}" for k in data.keys())
        self._conn.execute(
            f"INSERT INTO memes ({columns}) VALUES ({placeholders})",
            data,
        )

    def get_meme(self, meme_id: str) -> sqlite3.Row | None:
        return self._conn.execute(
            "SELECT * FROM memes WHERE meme_id = ?", (meme_id,)
        ).fetchone()

    def exists_by_platform_post(
        self, platform: str, original_post_id: str
    ) -> bool:
        row = self._conn.execute(
            """
            SELECT 1 FROM memes
            WHERE source_platform = ? AND original_post_id = ?
            LIMIT 1
            """,
            (platform, original_post_id),
        ).fetchone()
        return row is not None

    def known_post_ids(self, platform: str) -> set[str]:
        rows = self._conn.execute(
            """
            SELECT original_post_id FROM memes
            WHERE source_platform = ? AND original_post_id IS NOT NULL
            """,
            (platform,),
        ).fetchall()
        return {str(row["original_post_id"]) for row in rows}

    def set_pipeline_stage(
        self,
        meme_id: str,
        stage: PipelineStage,
        *,
        failure_reason: str | None = None,
        retryable: bool = True,
    ) -> None:
        now = _utc_now()
        self._conn.execute(
            """
            INSERT INTO meme_pipeline_state(
                meme_id, stage, updated_at, stage_updated_at,
                failure_reason, retryable
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(meme_id) DO UPDATE SET
                stage = excluded.stage,
                updated_at = excluded.updated_at,
                stage_updated_at = excluded.stage_updated_at,
                failure_reason = excluded.failure_reason,
                retryable = excluded.retryable
            """,
            (
                meme_id,
                stage.value,
                now,
                now,
                failure_reason,
                1 if retryable else 0,
            ),
        )

    def set_pipeline_failure(
        self,
        meme_id: str,
        stage: PipelineStage,
        reason: str,
        *,
        retryable: bool = True,
    ) -> None:
        now = _utc_now()
        self._conn.execute(
            """
            INSERT INTO meme_pipeline_state(
                meme_id, stage, updated_at, stage_updated_at,
                failure_reason, retryable
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(meme_id) DO UPDATE SET
                updated_at = excluded.updated_at,
                stage_updated_at = excluded.stage_updated_at,
                failure_reason = excluded.failure_reason,
                retryable = excluded.retryable
            """,
            (meme_id, stage.value, now, now, reason, 1 if retryable else 0),
        )

    def get_pipeline_stage(self, meme_id: str) -> PipelineStage | None:
        row = self._conn.execute(
            "SELECT stage FROM meme_pipeline_state WHERE meme_id = ?",
            (meme_id,),
        ).fetchone()
        if row is None:
            return None
        return PipelineStage(str(row["stage"]))

    def get_pipeline_state(self, meme_id: str) -> PipelineState | None:
        row = self._conn.execute(
            """
            SELECT meme_id, stage, updated_at, stage_updated_at,
                   failure_reason, retryable
            FROM meme_pipeline_state WHERE meme_id = ?
            """,
            (meme_id,),
        ).fetchone()
        if row is None:
            return None
        return PipelineState(
            meme_id=str(row["meme_id"]),
            stage=str(row["stage"]),
            updated_at=str(row["updated_at"]),
            stage_updated_at=str(row["stage_updated_at"]),
            failure_reason=row["failure_reason"],
            retryable=bool(row["retryable"]),
        )

    def set_embedding_id(self, meme_id: str, embedding_id: str) -> None:
        self._conn.execute(
            "UPDATE memes SET embedding_id = ? WHERE meme_id = ?",
            (embedding_id, meme_id),
        )

    def set_sanitized_path(self, meme_id: str, path: str) -> None:
        self._conn.execute(
            "UPDATE memes SET sanitized_file_path = ? WHERE meme_id = ?",
            (path, meme_id),
        )

    def set_ocr_result(
        self,
        meme_id: str,
        ocr_text: str | None,
        detected_language: str | None,
        ocr_confidence: float | None,
    ) -> None:
        self._conn.execute(
            """
            UPDATE memes
            SET ocr_text = ?, detected_language = ?, ocr_confidence = ?
            WHERE meme_id = ?
            """,
            (ocr_text, detected_language, ocr_confidence, meme_id),
        )

    def set_duplicate_status(self, meme_id: str, status: str) -> None:
        self._conn.execute(
            "UPDATE memes SET duplicate_status = ? WHERE meme_id = ?",
            (status, meme_id),
        )

    def set_nsfw_flag(self, meme_id: str, flag: bool | None) -> None:
        self._conn.execute(
            "UPDATE memes SET nsfw_flag = ? WHERE meme_id = ?",
            (None if flag is None else (1 if flag else 0), meme_id),
        )

    def set_detected_language(self, meme_id: str, language: str | None) -> None:
        self._conn.execute(
            "UPDATE memes SET detected_language = ? WHERE meme_id = ?",
            (language, meme_id),
        )

    def set_content_flags(
        self, meme_id: str, flags: list[str] | tuple[str, ...]
    ) -> None:
        """Store content flags as JSON and keep nsfw_flag in sync."""
        flag_list = [str(f) for f in (flags or ())]
        nsfw_flag = 1 if "nsfw" in flag_list else 0
        self._conn.execute(
            """
            UPDATE memes
            SET content_flags = ?, nsfw_flag = ?
            WHERE meme_id = ?
            """,
            (json.dumps(flag_list, ensure_ascii=False), nsfw_flag, meme_id),
        )

    def set_collection_id(self, meme_id: str, collection_id: str) -> None:
        self._conn.execute(
            "UPDATE memes SET collection_id = ? WHERE meme_id = ?",
            (collection_id, meme_id),
        )
