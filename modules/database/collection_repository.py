"""CRUD for ``collections`` (Block 8 human review)."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class CollectionRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._conn = connection

    def create_collection(
        self,
        name: str,
        *,
        theme: str | None = None,
        language: str | None = None,
        notes: str | None = None,
    ) -> str:
        """Insert a new collection and return its generated id."""
        collection_id = f"col-{uuid.uuid4().hex[:12]}"
        self._conn.execute(
            """
            INSERT INTO collections (
                collection_id, collection_name, created_at, theme, language, notes
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (collection_id, name, _utc_now(), theme, language, notes),
        )
        return collection_id

    def get_collection(self, collection_id: str) -> sqlite3.Row | None:
        return self._conn.execute(
            "SELECT * FROM collections WHERE collection_id = ?",
            (collection_id,),
        ).fetchone()
