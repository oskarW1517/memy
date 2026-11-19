"""
Vector storage and native similarity search (sqlite-vec / sqlite-vss).
"""

from __future__ import annotations

import sqlite3
from typing import Sequence

from modules.database.models import SimilarMeme
from modules.database.pipeline import PipelineStage
from modules.database.meme_repository import MemeRepository
from modules.database.vector_extension import VectorBackendKind, VectorExtensionInfo


def _serialize_embedding(
    embedding: Sequence[float], backend: VectorBackendKind
) -> bytes:
    if backend == VectorBackendKind.SQLITE_VEC:
        from sqlite_vec import serialize_float32  # type: ignore[import-untyped]

        return serialize_float32(list(embedding))

    # sqlite-vss commonly accepts float32 blobs via struct pack
    import struct

    return struct.pack(f"{len(embedding)}f", *embedding)


class EmbeddingRepository:
    """
    Store/query CLIP vectors in ``meme_vectors`` virtual table.

    Intended to be called from a **background worker**, not inline during scrape.
    """

    def __init__(
        self,
        connection: sqlite3.Connection,
        extension: VectorExtensionInfo,
    ) -> None:
        self._conn = connection
        self._extension = extension
        self._memes = MemeRepository(connection)

    def upsert_embedding(self, meme_id: str, embedding: Sequence[float]) -> None:
        blob = _serialize_embedding(embedding, self._extension.kind)
        # vec0/vss0 virtual tables do not support UPSERT — replace by delete+insert.
        self._conn.execute("DELETE FROM meme_vectors WHERE meme_id = ?", (meme_id,))
        self._conn.execute(
            "INSERT INTO meme_vectors(meme_id, embedding) VALUES (?, ?)",
            (meme_id, blob),
        )

        self._memes.set_embedding_id(meme_id, meme_id)
        self._memes.set_pipeline_stage(meme_id, PipelineStage.EMBEDDING_READY)

    def get_embedding(self, meme_id: str) -> list[float] | None:
        """Read a stored vector back as floats (duplicate scans)."""
        row = self._conn.execute(
            "SELECT embedding FROM meme_vectors WHERE meme_id = ?", (meme_id,)
        ).fetchone()
        if row is None or row["embedding"] is None:
            return None
        import struct

        blob = bytes(row["embedding"])
        count = len(blob) // 4
        return list(struct.unpack(f"<{count}f", blob))

    def search_similar(
        self,
        query_embedding: Sequence[float],
        *,
        limit: int = 10,
        exclude_meme_id: str | None = None,
    ) -> list[SimilarMeme]:
        if self._extension.kind == VectorBackendKind.SQLITE_VEC:
            return self._search_sqlite_vec(
                query_embedding, limit=limit, exclude_meme_id=exclude_meme_id
            )
        if self._extension.kind == VectorBackendKind.SQLITE_VSS:
            return self._search_sqlite_vss(
                query_embedding, limit=limit, exclude_meme_id=exclude_meme_id
            )
        raise RuntimeError("Vector extension not loaded")

    def _search_sqlite_vec(
        self,
        query_embedding: Sequence[float],
        *,
        limit: int,
        exclude_meme_id: str | None,
    ) -> list[SimilarMeme]:
        from sqlite_vec import serialize_float32  # type: ignore[import-untyped]

        query_blob = serialize_float32(list(query_embedding))
        sql = """
            SELECT meme_id, distance
            FROM meme_vectors
            WHERE embedding MATCH ?
              AND k = ?
            ORDER BY distance
        """
        rows = self._conn.execute(sql, (query_blob, limit + 1)).fetchall()
        results: list[SimilarMeme] = []
        for row in rows:
            meme_id = str(row["meme_id"])
            if exclude_meme_id and meme_id == exclude_meme_id:
                continue
            results.append(
                SimilarMeme(meme_id=meme_id, distance=float(row["distance"]))
            )
            if len(results) >= limit:
                break
        return results

    def _search_sqlite_vss(
        self,
        query_embedding: Sequence[float],
        *,
        limit: int,
        exclude_meme_id: str | None,
    ) -> list[SimilarMeme]:
        blob = _serialize_embedding(query_embedding, VectorBackendKind.SQLITE_VSS)
        sql = """
            SELECT meme_id, distance
            FROM meme_vectors
            WHERE vss_search(embedding, ?)
            LIMIT ?
        """
        try:
            rows = self._conn.execute(sql, (blob, limit + 1)).fetchall()
        except sqlite3.OperationalError as exc:
            raise RuntimeError(
                "sqlite-vss search failed — verify vss0 table schema for your build."
            ) from exc

        results: list[SimilarMeme] = []
        for row in rows:
            meme_id = str(row[0] if not hasattr(row, "keys") else row["meme_id"])
            distance = float(row[1] if not hasattr(row, "keys") else row["distance"])
            if exclude_meme_id and meme_id == exclude_meme_id:
                continue
            results.append(SimilarMeme(meme_id=meme_id, distance=distance))
            if len(results) >= limit:
                break
        return results
