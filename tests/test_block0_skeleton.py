"""Sanity checks for Block 0 project skeleton."""

from __future__ import annotations

import unittest

from modules.utils.paths import get_project_root, inputs_dir


class Block0SkeletonTests(unittest.TestCase):
    def test_project_root_contains_prd(self) -> None:
        root = get_project_root()
        self.assertTrue((root / "PRD-meme-engine.md").is_file())

    def test_inputs_dir_exists(self) -> None:
        self.assertTrue(inputs_dir().is_dir())
        self.assertTrue((inputs_dir("scrape_targets.json")).is_file())


if __name__ == "__main__":
    unittest.main()
