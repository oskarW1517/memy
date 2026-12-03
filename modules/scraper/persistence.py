from __future__ import annotations

import json
import sqlite3

from modules.database.meme_repository import MemeRepository
from modules.database.models import MemeRecord
from modules.database.pipeline import PipelineStage
from modules.scraper.metadata.source_schema import SourceMetadata

def save_source_to_database(
    connection: sqlite3.Connection,
    source: SourceMetadata,
) -> None:
    repo = MemeRepository(connection)
    if repo.exists_by_platform_post(source.platform, source.original_post_id):
        return

    record = MemeRecord(
        meme_id=source.meme_id,
        source_platform=source.platform,
        source_url=source.source_url,
        original_post_id=source.original_post_id,
        download_timestamp=source.scraped_at,
        post_timestamp=source.post_timestamp,
        local_file_path=source.local_file_path,
        media_type=source.media_type,
        mime_type=source.mime_type,
        caption_text=source.caption_text,
        author_username=source.author_username,
        likes_count=source.likes_count,
        comments_count=source.comments_count,
        tags=json.dumps(source.platform_tags),
        categories=json.dumps(source.categories),
    )
    repo.insert_meme(record)
    repo.set_pipeline_stage(source.meme_id, PipelineStage.SCRAPED)
    # Commit per source so a crash mid-run never loses already-collected posts.
    # Scrapers share one WAL-mode DB; these commits are cheap and safe.
    connection.commit()
