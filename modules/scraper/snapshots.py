"""
Raw scrape snapshot writer for parser recovery and debugging.
"""

from __future__ import annotations

import gzip
import json
from dataclasses import dataclass
from pathlib import Path

from modules.scraper.media.resolution import (
    MediaResolutionMetadata,
    SourceFidelityMetadata,
)
from modules.scraper.metadata.source_schema import SourceMetadata
from modules.scraper.observability import ScrapeObservabilityNotes
from modules.utils.paths import scrape_snapshots_dir


@dataclass(frozen=True)
class SnapshotPaths:
    root: Path
    source_metadata_json: Path
    source_url_txt: Path
    media_url_txt: Path
    page_html_gz: Path
    media_resolution_json: Path
    source_fidelity_json: Path
    observability_json: Path


def snapshot_paths(platform: str, meme_id: str) -> SnapshotPaths:
    root = scrape_snapshots_dir(platform, meme_id)
    return SnapshotPaths(
        root=root,
        source_metadata_json=root.joinpath("source_metadata.json"),
        source_url_txt=root.joinpath("source_url.txt"),
        media_url_txt=root.joinpath("media_url.txt"),
        page_html_gz=root.joinpath("page.html.gz"),
        media_resolution_json=root.joinpath("media_resolution.json"),
        source_fidelity_json=root.joinpath("source_fidelity.json"),
        observability_json=root.joinpath("observability.json"),
    )


def write_scrape_snapshot(
    source: SourceMetadata,
    *,
    page_html: str | None = None,
    media_resolution: MediaResolutionMetadata | None = None,
    observability: ScrapeObservabilityNotes | None = None,
) -> SnapshotPaths:
    """
    Persist normalized **source** metadata and optional debug artifacts.
    """
    paths = snapshot_paths(source.platform, source.meme_id)
    paths.root.mkdir(parents=True, exist_ok=True)

    source.write_json(paths.source_metadata_json)
    paths.source_url_txt.write_text(source.source_url, encoding="utf-8")
    paths.media_url_txt.write_text(source.media_url, encoding="utf-8")

    if page_html:
        with gzip.open(paths.page_html_gz, "wt", encoding="utf-8") as handle:
            handle.write(page_html)

    if media_resolution is not None:
        paths.media_resolution_json.write_text(
            json.dumps(media_resolution.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        fidelity = SourceFidelityMetadata.from_resolution(media_resolution)
        paths.source_fidelity_json.write_text(
            json.dumps(fidelity.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    if observability is not None:
        observability.write_json(paths.observability_json)

    return paths
