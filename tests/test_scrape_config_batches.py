from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from modules.scraper.scrape_config import (
    ScrapeTarget,
    get_target_for_platform,
    load_scrape_targets,
    plan_scrape_batches,
)

def _target(
    platform: str,
    persona_id: str,
    *,
    enabled: bool = True,
    mode: str = "trending",
    limit: int = 10,
) -> ScrapeTarget:
    return ScrapeTarget(
        platform=platform,
        enabled=enabled,
        mode=mode,
        limit=limit,
        persona_id=persona_id,
    )

class PlanScrapeBatchesTests(unittest.TestCase):
    def test_empty_target_list(self) -> None:
        self.assertEqual(plan_scrape_batches([]), [])

    def test_distinct_personas_yield_single_parallel_batch(self) -> None:
        targets = [_target("9gag", "persona-1"), _target("jebzdzidy", "persona-2")]

        batches = plan_scrape_batches(targets)

        self.assertEqual(len(batches), 1)
        self.assertEqual([t.platform for t in batches[0]], ["9gag", "jebzdzidy"])

    def test_shared_persona_forces_sequential_batches(self) -> None:
        targets = [
            _target("9gag", "persona-1"),
            _target("jebzdzidy", "persona-1"),
            _target("meflo", "persona-1"),
        ]

        batches = plan_scrape_batches(targets)

        self.assertEqual(len(batches), 3)
        self.assertEqual([[t.platform for t in b] for b in batches], [
            ["9gag"],
            ["jebzdzidy"],
            ["meflo"],
        ])

    def test_mixed_personas_use_minimal_batches_without_conflicts(self) -> None:
        targets = [
            _target("a", "persona-1"),
            _target("b", "persona-1"),
            _target("c", "persona-2"),
            _target("d", "persona-3"),
            _target("e", "persona-1"),
        ]

        batches = plan_scrape_batches(targets)

        # persona-1 appears 3 times, so at least 3 batches are required.
        self.assertEqual(len(batches), 3)
        for batch in batches:
            personas = [t.persona_id for t in batch]
            self.assertEqual(len(personas), len(set(personas)))
        planned = {t.platform for batch in batches for t in batch}
        self.assertEqual(planned, {"a", "b", "c", "d", "e"})

class LoadScrapeTargetsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write(self, payload: dict) -> Path:
        path = Path(self._tmp.name) / "scrape_targets.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_defaults_are_applied(self) -> None:
        path = self._write(
            {
                "targets": [
                    {"platform": "9gag", "persona_id": "persona-1"},
                    {
                        "platform": "jebzdzidy",
                        "enabled": False,
                        "mode": "hot",
                        "limit": 25,
                        "persona_id": "persona-2",
                        "notes": "logged in",
                    },
                ]
            }
        )

        targets = load_scrape_targets(path)

        self.assertEqual(targets[0].mode, "trending")
        self.assertEqual(targets[0].limit, 10)
        self.assertTrue(targets[0].enabled)
        self.assertEqual(targets[1].mode, "hot")
        self.assertEqual(targets[1].limit, 25)
        self.assertEqual(targets[1].persona_id, "persona-2")
        self.assertEqual(targets[1].notes, "logged in")

    def _seed(self) -> Path:
        return self._write(
            {
                "targets": [
                    {"platform": "9gag", "persona_id": "persona-1"},
                    {"platform": "jebzdzidy", "enabled": False},
                ]
            }
        )

    def test_get_target_for_platform_returns_enabled_match(self) -> None:
        path = self._seed()
        target = get_target_for_platform("9gag", path)
        self.assertIsNotNone(target)
        self.assertEqual(target.persona_id, "persona-1")

    def test_disabled_platform_is_not_returned(self) -> None:
        path = self._seed()
        self.assertIsNone(get_target_for_platform("jebzdzidy", path))

    def test_unknown_platform_returns_none(self) -> None:
        path = self._seed()
        self.assertIsNone(get_target_for_platform("unknown", path))

if __name__ == "__main__":
    unittest.main()
