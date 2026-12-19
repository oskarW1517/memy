# memy

**Work in progress** — A local meme pipeline that scrapes, cleans, understands, and ranks memes entirely on your own machine. Python 3.14, SQLite at the core, no cloud services.

## Project Status

**🚧 Active development** — Core pipeline working end-to-end (246 tests passing, 46 memes collected from 9gag and jebzdzidy). Dashboard UI functional with real-time job monitoring. Currently focused on:

- ✅ Stable scraping from 9gag and jebzdzidy
- ✅ OCR text extraction (EasyOCR + Tesseract)
- ✅ Embedding-based deduplication (sentence-transformers + sqlite-vec)
- ✅ NSFW content filtering (local transformers)
- ✅ Flask dashboard with job queue
- 🚧 Adding more scrape targets (reddit, twitter, etc.)
- 🚧 Improving video/gif handling and preview
- 🚧 Better error handling for dead posts and 404s
- 🚧 Performance optimization for large collections

## What it does

```
scrape → sanitize → OCR → understand → filter → rank → human review
```

1. **Scrape** — Selenium-driven Chrome sessions (persona-based, authenticated or anonymous) pull posts from configured targets (9gag; more targets pluggable via `inputs/scrape_targets.json`).
2. **Sanitize & store** — media is downloaded, normalized and catalogued in SQLite.
3. **OCR** — text is extracted from meme images with EasyOCR + Tesseract.
4. **Understand** — language detection (`langdetect`) and image/text embeddings (`sentence-transformers` / `transformers` + `torch`); near-duplicate detection via vector search stored in SQLite (`sqlite-vec`).
5. **Filter** — a local NSFW analyzer (`transformers`) flags unwanted content before it reaches the review queue.
6. **Rank** — rule-based scoring driven by human-editable JSON (`inputs/ranking_rules.json`, `inputs/upload_rules.json`).
7. **Review** — a local Flask dashboard gives human-in-the-loop approve/reject over ranked candidates, with an activity log and job status.

Every stage is also a single CLI command through `launcher.py`.

## Screenshots

| | |
|---|---|
| ![Dashboard stats and activity log](screenshots/Screenshot_5.png) | ![Pipeline actions and meme browser](screenshots/Screenshot_2.png) |
| **Stats & activity log** — collection counts, pipeline funnel, NSFW flags and a live job log with per-task success/error counts. | **Actions & browser** — one-click pipeline stages (scrape, OCR, embed, dedupe, rank), top upload candidates and a preview table of scraped memes. |
| ![Overview: funnels, duplicates, languages, alerts](screenshots/Screenshot_1.png) | |
| **Overview** — dedupe status per platform, language breakdown, content flags, duplicate queue and job alerts. | |

## Quick start

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.lock.txt
copy .env.example .env
python launcher.py db init
python launcher.py status
python launcher.py scrape 9gag --persona persona-1 --mode authenticated --limit 10
python launcher.py pipeline --limit 5
python launcher.py rank
python launcher.py dashboard --port 5057
python -m unittest discover -s tests
```

Copy `credentials/accounts.json.example` to `credentials/accounts.json` and edit locally (never commit it).

## Project structure

```
launcher.py        CLI entry point for every pipeline command
modules/           pipeline modules
  scraper/         Selenium scraping, personas, browser behavior
  browser_manager/ Chrome profile/session management
  database/        SQLite schema and access
  ocr/             EasyOCR / Tesseract text extraction
  embeddings/      image+text embeddings, sqlite-vec dedup
  analyzer/        NSFW + language analysis
  ranking/         rule-based scoring
  dedup/           near-duplicate handling
  hitl/            human-in-the-loop review support
  utils/           shared utilities (JSON IO, timing, etc.)
dashboard/         Flask UI (templates + static)
inputs/            human-maintained config (targets, rules, language prefs)
tests/             20 test modules (unittest, 246 tests)
data/              machine-managed: media, SQLite DB, OCR output, logs (gitignored)
```

## Configuration

- `.env` (see `.env.example`) — DB path, embedding dimension, vector backend, browser behavior, log level.
- `inputs/*.json` — scrape targets, ranking rules, upload rules, language preferences.

## Notes

- **Personal/local tool**: scraping is for personal use only — respect site terms and rate limits.
- **All processing is local**: nothing is uploaded anywhere. Your data stays on your machine.
- **Work in progress**: This project is actively under development. The core pipeline is functional, but expect rough edges and ongoing improvements.
- **Python 3.14**: Requires Python 3.14+ (uses latest features like `asyncio` improvements and pattern matching enhancements).

## Tech stack

- **Python 3.14** — Core language
- **SQLite** — Primary database (with `sqlite-vec` for vector search)
- **Selenium** — Browser automation for scraping
- **sentence-transformers / transformers** — Image and text embeddings
- **EasyOCR + Tesseract** — Text extraction from images
- **Flask** — Dashboard UI
- **246 unit tests** — Comprehensive test coverage

## Roadmap

- [x] Core pipeline (scrape → OCR → embed → rank)
- [x] Dashboard with job monitoring
- [x] Duplicate detection
- [x] NSFW filtering
- [ ] More scrape targets (reddit, twitter, instagram)
- [ ] Video/gif handling improvements
- [ ] Performance optimization for large collections
- [ ] Better error handling and recovery
- [ ] Export formats (CSV, JSON, Parquet)

## License

MIT (see LICENSE).