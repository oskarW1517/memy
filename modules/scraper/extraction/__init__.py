"""Two-stage feed → post-page extraction contracts."""

from modules.scraper.extraction.two_stage import (
    FeedDiscoveryStage,
    FeedPostRef,
    PostPageExtraction,
    PostPageExtractionStage,
    TwoStagePlatformExtractor,
)

__all__ = [
    "FeedDiscoveryStage",
    "FeedPostRef",
    "PostPageExtraction",
    "PostPageExtractionStage",
    "TwoStagePlatformExtractor",
]
