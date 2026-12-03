from __future__ import annotations

import sqlite3

from modules.database.config import DatabaseConfig
from modules.database.vector_extension import VectorBackendKind, VectorExtensionInfo

SCHEMA_VERSION = 5

DUPLICATE_STATUSES = (
    "unique",
    "exact_duplicate",
    "variant",
    "needs_review",
)

EMBEDDING_TASK_STATUSES = (
    "pending",
    "processing",
    "completed",
    "failed",
    "cancelled",
)

def _exec_many(connection: sqlite3.Connection, statements: list[str]) -> None:
    for sql in statements:
        connection.execute(sql)

def _table_has_column(connection: sqlite3.Connection, table: str, column: str) -> bool:
    rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    return any(str(row[1]) == column for row in rows)

def _core_tables() -> list[str]:
    return [
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version     INTEGER PRIMARY KEY,
            applied_at  TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS database_meta (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS collections (
            collection_id   TEXT PRIMARY KEY,
            collection_name TEXT,
            created_at      TEXT,
            theme           TEXT,
            language        TEXT,
            notes           TEXT
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS memes (
            meme_id                TEXT PRIMARY KEY,
            source_platform        TEXT,
            source_url             TEXT,
            original_post_id       TEXT,
            download_timestamp     TEXT,
            post_timestamp         TEXT,
            local_file_path        TEXT,
            sanitized_file_path    TEXT,
            thumbnail_path         TEXT,
            media_type             TEXT,
            mime_type              TEXT,
            detected_language      TEXT,
            ocr_text               TEXT,
            ocr_confidence         REAL,
            caption_text           TEXT,
            author_username        TEXT,
            likes_count            INTEGER,
            comments_count         INTEGER,
            tags                   TEXT,
            categories             TEXT,
            nsfw_flag              INTEGER,
            duplicate_status       TEXT NOT NULL DEFAULT 'unique'
                CHECK (duplicate_status IN (
                    'unique', 'exact_duplicate', 'variant', 'needs_review'
                )),
            collection_id          TEXT,
            embedding_id           TEXT,
            upload_status          TEXT,
            human_review_required  INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (collection_id) REFERENCES collections(collection_id)
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_memes_platform
            ON memes(source_platform)
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_memes_duplicate_status
            ON memes(duplicate_status)
        """,
        """
        CREATE TABLE IF NOT EXISTS meme_pipeline_state (
            meme_id           TEXT PRIMARY KEY,
            stage             TEXT NOT NULL,
            updated_at        TEXT NOT NULL,
            stage_updated_at  TEXT NOT NULL,
            failure_reason    TEXT,
            retryable         INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (meme_id) REFERENCES memes(meme_id) ON DELETE CASCADE
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS embedding_tasks (
            task_id        TEXT PRIMARY KEY,
            meme_id        TEXT NOT NULL,
            status         TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN (
                    'pending', 'processing', 'completed', 'failed', 'cancelled'
                )),
            priority       INTEGER NOT NULL DEFAULT 0,
            created_at     TEXT NOT NULL,
            available_at   TEXT NOT NULL,
            started_at     TEXT,
            completed_at   TEXT,
            locked_at      TEXT,
            worker_id      TEXT,
            retry_count    INTEGER NOT NULL DEFAULT 0,
            attempt_count  INTEGER NOT NULL DEFAULT 0,
            max_attempts   INTEGER NOT NULL DEFAULT 3,
            last_error     TEXT,
            FOREIGN KEY (meme_id) REFERENCES memes(meme_id) ON DELETE CASCADE
        )
        """,
        """
        CREATE INDEX IF NOT EXISTS idx_embedding_tasks_claim
            ON embedding_tasks(
                status, available_at, priority DESC, created_at
            )
        """,
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_embedding_tasks_active_meme
            ON embedding_tasks(meme_id)
            WHERE status IN ('pending', 'processing')
        """,
    ]

def _migrate_to_v2(connection: sqlite3.Connection) -> None:
    if not _table_has_column(connection, "meme_pipeline_state", "stage_updated_at"):
        connection.execute(
            "ALTER TABLE meme_pipeline_state ADD COLUMN stage_updated_at TEXT"
        )
    if not _table_has_column(connection, "meme_pipeline_state", "failure_reason"):
        connection.execute(
            "ALTER TABLE meme_pipeline_state ADD COLUMN failure_reason TEXT"
        )
    if not _table_has_column(connection, "meme_pipeline_state", "retryable"):
        connection.execute(
            """
            ALTER TABLE meme_pipeline_state
            ADD COLUMN retryable INTEGER NOT NULL DEFAULT 1
            """
        )

    connection.execute(
        """
        UPDATE meme_pipeline_state
        SET stage_updated_at = COALESCE(stage_updated_at, updated_at)
        WHERE stage_updated_at IS NULL
        """
    )

    if not _table_has_column(connection, "embedding_tasks", "locked_at"):
        connection.execute("ALTER TABLE embedding_tasks ADD COLUMN locked_at TEXT")

    if not _table_has_column(connection, "embedding_tasks", "retry_count"):
        connection.execute(
            """
            ALTER TABLE embedding_tasks
            ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0
            """
        )
        connection.execute(
            """
            UPDATE embedding_tasks
            SET retry_count = COALESCE(attempt_count, 0)
            WHERE retry_count = 0 AND attempt_count > 0
            """
        )

    connection.execute(
        """
        INSERT INTO schema_migrations(version, applied_at)
        VALUES (2, datetime('now'))
        """
    )
    connection.execute(
        """
        INSERT INTO database_meta(key, value) VALUES ('schema_version', '2')
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """
    )

def _migrate_to_v3(connection: sqlite3.Connection) -> None:
    if not _table_has_column(connection, "memes", "ocr_confidence"):
        connection.execute("ALTER TABLE memes ADD COLUMN ocr_confidence REAL")

    connection.execute(
        """
        INSERT INTO schema_migrations(version, applied_at)
        VALUES (3, datetime('now'))
        """
    )
    connection.execute(
        """
        INSERT INTO database_meta(key, value) VALUES ('schema_version', '3')
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """
    )

def _migrate_to_v4(connection: sqlite3.Connection) -> None:
    if not _table_has_column(connection, "memes", "tags"):
        connection.execute("ALTER TABLE memes ADD COLUMN tags TEXT")
    if not _table_has_column(connection, "memes", "categories"):
        connection.execute("ALTER TABLE memes ADD COLUMN categories TEXT")

    connection.execute(
        """
        INSERT INTO schema_migrations(version, applied_at)
        VALUES (4, datetime('now'))
        """
    )
    connection.execute(
        """
        INSERT INTO database_meta(key, value) VALUES ('schema_version', '4')
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """
    )

def _migrate_to_v5(connection: sqlite3.Connection) -> None:
    if not _table_has_column(connection, "memes", "content_flags"):
        connection.execute("ALTER TABLE memes ADD COLUMN content_flags TEXT")

    connection.execute(
        """
        INSERT INTO schema_migrations(version, applied_at)
        VALUES (5, datetime('now'))
        """
    )
    connection.execute(
        """
        INSERT INTO database_meta(key, value) VALUES ('schema_version', '5')
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """
    )

def _create_vec_table(
    connection: sqlite3.Connection,
    config: DatabaseConfig,
    extension: VectorExtensionInfo,
) -> None:
    dim = config.clip_embedding_dimensions
    if extension.kind == VectorBackendKind.SQLITE_VEC:
        connection.execute(
            f"""
            CREATE VIRTUAL TABLE IF NOT EXISTS meme_vectors USING vec0(
                meme_id TEXT PRIMARY KEY,
                embedding float[{dim}]
            )
            """
        )
        return

    if extension.kind == VectorBackendKind.SQLITE_VSS:
        connection.execute(
            f"""
            CREATE VIRTUAL TABLE IF NOT EXISTS meme_vectors USING vss0(
                meme_id(1),
                embedding({dim})
            )
            """
        )
        return

    raise RuntimeError(
        f"Cannot create vector table: {extension.error or 'vector extension unavailable'}"
    )

def _current_schema_version(connection: sqlite3.Connection) -> int:
    row = connection.execute(
        "SELECT COALESCE(MAX(version), 0) FROM schema_migrations"
    ).fetchone()
    return int(row[0]) if row else 0

def apply_migrations(
    connection: sqlite3.Connection,
    config: DatabaseConfig,
    extension: VectorExtensionInfo,
) -> None:
    _exec_many(connection, _core_tables())
    current = _current_schema_version(connection)

    if current > SCHEMA_VERSION:
        raise RuntimeError(
            f"Database schema v{current} is newer than application v{SCHEMA_VERSION}"
        )

    if current < 1:
        connection.execute(
            "INSERT INTO schema_migrations(version, applied_at) VALUES (1, datetime('now'))"
        )
        connection.execute(
            """
            INSERT INTO database_meta(key, value) VALUES
                ('schema_version', ?),
                ('clip_embedding_dimensions', ?),
                ('vector_backend', ?),
                ('vector_extension_version', ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (
                "1",
                str(config.clip_embedding_dimensions),
                extension.kind.value,
                extension.version or "",
            ),
        )
        _create_vec_table(connection, config, extension)
        current = 1

    if current < 2:
        _migrate_to_v2(connection)

    if current < 3:
        _migrate_to_v3(connection)

    if current < 4:
        _migrate_to_v4(connection)

    if current < 5:
        _migrate_to_v5(connection)

    cursor = connection.execute(
        """
        SELECT name FROM sqlite_master
        WHERE type = 'table' AND name = 'meme_vectors'
        """
    )
    if cursor.fetchone() is None and extension.kind != VectorBackendKind.UNAVAILABLE:
        _create_vec_table(connection, config, extension)

    connection.execute(
        """
        INSERT INTO database_meta(key, value) VALUES ('schema_version', ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (str(SCHEMA_VERSION),),
    )
    connection.commit()
