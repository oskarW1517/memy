"""
Load native SQLite vector extensions (sqlite-vec primary, sqlite-vss fallback).

No JSON/BLOB cosine hacks — vector search must use vec0 / vss virtual tables.
"""

from __future__ import annotations

import enum
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from modules.database.config import DatabaseConfig


class VectorBackendKind(enum.StrEnum):
    SQLITE_VEC = "sqlite-vec"
    SQLITE_VSS = "sqlite-vss"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class VectorExtensionInfo:
    kind: VectorBackendKind
    version: str | None
    error: str | None = None


def _load_sqlite_vec(connection: sqlite3.Connection) -> VectorExtensionInfo:
    import sqlite_vec  # type: ignore[import-untyped]

    connection.enable_load_extension(True)
    try:
        sqlite_vec.load(connection)
    finally:
        connection.enable_load_extension(False)

    row = connection.execute("SELECT vec_version()").fetchone()
    version = str(row[0]) if row else None
    return VectorExtensionInfo(kind=VectorBackendKind.SQLITE_VEC, version=version)


def _load_sqlite_vss(
    connection: sqlite3.Connection, extension_path: Path | None
) -> VectorExtensionInfo:
    connection.enable_load_extension(True)
    try:
        try:
            import sqlite_vss  # type: ignore[import-not-found]

            sqlite_vss.load(connection)
        except ImportError:
            if extension_path is None or not extension_path.is_file():
                raise RuntimeError(
                    "sqlite-vss Python package not installed and "
                    "SQLITE_VSS_EXTENSION_PATH is not set to a valid extension file."
                ) from None
            connection.load_extension(str(extension_path))
    finally:
        connection.enable_load_extension(False)

    for sql in ("SELECT vss_version()", "SELECT sqlite_vss_version()"):
        try:
            row = connection.execute(sql).fetchone()
            if row:
                return VectorExtensionInfo(
                    kind=VectorBackendKind.SQLITE_VSS, version=str(row[0])
                )
        except sqlite3.OperationalError:
            continue

    return VectorExtensionInfo(kind=VectorBackendKind.SQLITE_VSS, version=None)


def load_vector_extension(
    connection: sqlite3.Connection, config: DatabaseConfig
) -> VectorExtensionInfo:
    """
    Load the configured vector backend into ``connection``.

    Order when ``vector_backend=auto``: sqlite-vec, then sqlite-vss.
    """
    preference = config.vector_backend
    errors: list[str] = []

    if preference in ("auto", "sqlite-vec"):
        try:
            return _load_sqlite_vec(connection)
        except Exception as exc:  # noqa: BLE001 — collect for fallback message
            errors.append(f"sqlite-vec: {exc}")

    if preference in ("auto", "sqlite-vss"):
        try:
            return _load_sqlite_vss(connection, config.sqlite_vss_extension_path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"sqlite-vss: {exc}")

    if preference not in ("auto", "sqlite-vec", "sqlite-vss"):
        raise ValueError(f"Unknown MEME_ENGINE_VECTOR_BACKEND={preference!r}")

    detail = "; ".join(errors) if errors else "no backends attempted"
    return VectorExtensionInfo(
        kind=VectorBackendKind.UNAVAILABLE,
        version=None,
        error=detail,
    )
