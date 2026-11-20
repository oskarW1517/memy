"""
Flask dashboard (Block 9).

Read-only web UI over the pipeline database: overview counts plus the
scraped memes themselves. See PRD-meme-engine.md §7 Build Plan, Block 9.
"""

from dashboard.app import create_app

__all__ = ["create_app"]
