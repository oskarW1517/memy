# scraper

## Block 3 — 9gag

Platform packages live under `ninegag/` (and `jebzdzidy/` in Block 4).

Each platform provides: `selectors.py`, `extractors.py`, `normalizers.py`, `downloader.py`, plus `feed.py` + `scraper.py`.

Shared: `media/`, `metadata/`, `snapshots.py`, `persistence.py`, `platforms/registry.py`.

```powershell
python launcher.py scrape 9gag --limit 10
```

See [ninegag/ARCHITECTURE.md](ninegag/ARCHITECTURE.md) and [stage-notes/block-03.txt](../../stage-notes/block-03.txt).
