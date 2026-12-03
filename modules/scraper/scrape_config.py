from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from modules.utils.paths import inputs_dir

@dataclass(frozen=True)
class ScrapeTarget:
    platform: str
    enabled: bool
    mode: str
    limit: int
    persona_id: str
    notes: str = ""

def load_scrape_targets(path: Path | None = None) -> list[ScrapeTarget]:
    config_path = path or inputs_dir("scrape_targets.json")
    data = json.loads(config_path.read_text(encoding="utf-8"))
    targets: list[ScrapeTarget] = []
    for raw in data.get("targets", []):
        targets.append(
            ScrapeTarget(
                platform=str(raw["platform"]),
                enabled=bool(raw.get("enabled", True)),
                mode=str(raw.get("mode", "trending")),
                limit=int(raw.get("limit", 10)),
                persona_id=str(raw.get("persona_id", "persona-1")),
                notes=str(raw.get("notes", "")),
            )
        )
    return targets

def get_target_for_platform(
    platform: str, path: Path | None = None
) -> ScrapeTarget | None:
    for target in load_scrape_targets(path):
        if target.platform == platform and target.enabled:
            return target
    return None

def plan_scrape_batches(targets: list[ScrapeTarget]) -> list[list[ScrapeTarget]]:
    """Split targets into sequential batches that can run concurrently.

    Two scrapers sharing a Chrome profile (persona_id) cannot run at the same
    time — Chrome locks its user-data-dir. Each batch therefore contains at
    most one target per persona. If every target uses a distinct persona this
    returns a single batch (full parallelism); otherwise it degrades to as few
    sequential batches as possible.
    """
    batches: list[list[ScrapeTarget]] = []
    for target in targets:
        for batch in batches:
            if all(t.persona_id != target.persona_id for t in batch):
                batch.append(target)
                break
        else:
            batches.append([target])
    return batches
