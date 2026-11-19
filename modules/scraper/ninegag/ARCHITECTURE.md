# 9gag scraper architecture (Block 3)

## Parser layers

| Module | Responsibility |
|--------|----------------|
| `selectors.py` | CSS/URLs only — edit when DOM changes |
| `extractors.py` | Feed cards + post fields from WebDriver |
| `normalizers.py` | `RawPostData` → `SourceMetadata` |
| `downloader.py` | Validated media save |
| `feed.py` | Scroll + dedupe iterator |
| `scraper.py` | Orchestration only |

## Feed deduplication

1. Load `known_post_ids` from SQLite for platform `9gag`.
2. `NineGagFeedIterator` maintains `seen_post_ids` while scrolling.
3. Each round calls `discover_feed_items()` on **current** DOM (not a static list).
4. Yields only new `post_id`; re-fetches element via `extract_post(driver, post_id)`.

## Snapshots

`data/scrape_snapshots/9gag/{meme_id}/` — see `modules/scraper/snapshots.py`.
