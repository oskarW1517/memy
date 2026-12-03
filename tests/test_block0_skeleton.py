from __future__ import annotations

import unittest

from modules.utils.paths import inputs_dir

class Block0SkeletonTests(unittest.TestCase):
    def test_inputs_dir_exists(self) -> None:
        self.assertTrue(inputs_dir().is_dir())
        self.assertTrue((inputs_dir("scrape_targets.json")).is_file())

if __name__ == "__main__":
    unittest.main()
