from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from modules.database.config import DatabaseConfig, load_database_config
from modules.database.schema import apply_migrations
from modules.database.vector_extension import (
    VectorBackendKind,
    VectorExtensionInfo,
    load_vector_extension,
)

class Database:

    def __init__(
        self,
        config: DatabaseConfig | None = None,
        *,
        initialize: bool = True,
    ) -> None:
        self.config = config or load_database_config()
        self.db_path: Path = self.config.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._connection = sqlite3.connect(str(self.db_path))
        self._connection.row_factory = sqlite3.Row
        # WAL + busy timeout so parallel scrapers (separate threads/processes)
        # can share the database file without "database is locked" errors.
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA busy_timeout=15000")
        self._connection.execute("PRAGMA foreign_keys = ON")

        self.vector_extension: VectorExtensionInfo = load_vector_extension(
            self._connection, self.config
        )

        if initialize:
            if self.vector_extension.kind == VectorBackendKind.UNAVAILABLE:
                raise RuntimeError(
                    "Vector extension could not be loaded. "
                    f"Detail: {self.vector_extension.error}"
                )
            apply_migrations(self._connection, self.config, self.vector_extension)

    @property
    def connection(self) -> sqlite3.Connection:
        return self._connection

    def close(self) -> None:
        self._connection.close()

    @contextmanager
    def transaction(self) -> Generator[sqlite3.Connection, None, None]:
        try:
            yield self._connection
            self._connection.commit()
        except Exception:
            self._connection.rollback()
            raise

_default_db: Database | None = None

def get_database(*, reinitialize: bool = False) -> Database:
    global _default_db
    if _default_db is None or reinitialize:
        if _default_db is not None:
            _default_db.close()
        _default_db = Database()
    return _default_db
