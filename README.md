# Meme Engine

Local-first, human-mimic meme intelligence and automation system (Python 3.12+).

**Architectural authority:** [PRD-meme-engine.md](PRD-meme-engine.md)

## Status

| Block | Description                         | Status       |
| ----- | ----------------------------------- | ------------ |
| 0     | Project skeleton, venv, git, folders | **Complete** |
| 1     | SQLite + sqlite-vec hybrid DB        | **Complete** |
| 2     | Browser manager + Chrome personas    | **Complete** |
| 3     | 9gag scraper foundation              | **Complete** |
| 4     | jebzdzidy / JBZD scraper             | **Complete** |
| 5     | Media sanitizer + validation         | **Complete** |
| 6     | OCR + language detection             | **Complete** |
| 7     | CLIP embeddings + duplicate engine   | **Complete** |
| 8     | Human review system (HITL)           | **Complete** |
| 9     | Flask dashboard                      | **Complete** |
| 10    | Ranking engine foundation            | Not started  |

## Quick start (Windows)

```powershell
cd C:\Users\John-PC\Desktop\memy
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python launcher.py db init
python launcher.py db status
python launcher.py status
```

Copy `credentials/accounts.json.example` to `credentials/accounts.json` and edit locally (never commit real passwords).

## Database & vectors (Block 1)

- **Metadata:** `data/metadata/sqlite/meme_engine.db` (PRD `memes`, `collections`, pipeline + queue tables).
- **Vectors:** Native **sqlite-vec** `vec0` virtual table `meme_vectors` — not JSON/BLOB similarity hacks.
- **Fallback:** **sqlite-vss** if vec cannot load (see [modules/database/ARCHITECTURE.md](modules/database/ARCHITECTURE.md)).
- **Deprecated:** `data/metadata/chromadb/` — folder kept for PRD tree compatibility only; **do not use in V1**.

### Processing pipeline (embedding is async)

```
scrape → sanitize → OCR → enqueue embedding task → background CLIP worker → dedupe scan
```

Embeddings are **not** generated during scraping. Block 1 provides `embedding_tasks` + `EmbeddingWorker`; CLIP inference (Block 7) runs via `python launcher.py embed`, duplicate classification via `python launcher.py dedupe`, and human review of ambiguous pairs (`needs_review`) via `python launcher.py review`. The whole post-scrape chain can be run in one go with `python launcher.py pipeline [--platform X]`, and `python launcher.py status` shows a live pipeline overview (stages, duplicate statuses, review queue).

## Browser personas (Block 2)

- **authenticated** — `browser_profiles/{persona}/chrome-data` (saved logins)
- **anonymous** — `browser_profiles/{persona}/chrome-data-anonymous` (logged-out browsing)
- Selenium + installed Chrome + Selenium Manager (`webdriver.Chrome()`)
- Profile lock check: `python launcher.py browser check-lock persona-1`

**No** cookie export/import, Playwright, or anti-detect stacks.

Stage notes: [stage-notes/block-02.txt](stage-notes/block-02.txt), [stage-notes/block-03.txt](stage-notes/block-03.txt), [stage-notes/block-04.txt](stage-notes/block-04.txt)

## Scraping (Blocks 3–4)

```powershell
python launcher.py scrape 9gag --persona persona-1 --mode authenticated --limit 10
python launcher.py scrape jebzdzidy --persona persona-1 --mode anonymous --limit 10
```

- **9gag:** `modules/scraper/ninegag/` — browser-first, API-assist ready
- **jebzdzidy:** `modules/scraper/jebzdzidy/` — two-stage (feed → post page), canonical host `jbzd.com.pl`
- Snapshots: `data/scrape_snapshots/{platform}/{meme_id}/`
- Raw media: `data/media/images/{platform}/`
- **Source** metadata only in DB; no OCR/embeddings during scrape

## Dashboard (Block 9)

```powershell
python launcher.py dashboard            # http://127.0.0.1:5000
python launcher.py dashboard --port 8080
# or directly: python -m dashboard.app
```

Read-only Flask UI over the pipeline DB — it shows what `python launcher.py status`
prints (pipeline funnel, duplicate breakdown, review queue, collections) **plus**
the scraped memes themselves with a media preview. It never writes to the database
or `inputs/`. Loopback only; stop with Ctrl+C.

The log is part of the dashboard: click **Activity log** in the top bar (or
**Open full log** on the Overview tab, or open `http://127.0.0.1:5000/log` directly)
to see the ordered execution history — CLI commands, dashboard jobs, dashboard
actions and module loggers all append to `data/logs/engine.log`, and the Overview
tab shows the latest events live without switching tabs.

## Layout

- `modules/database/` — SQLite, vec0, embedding queue
- `modules/browser_manager/` — Chrome persona paths (Block 2)
- `inputs/` — human-maintained config (**never overwritten by the app**)
- `data/` — machine-managed media, SQLite, OCR, logs
- `dashboard/` — Flask UI (Block 9)

## Development rules

- Build block-by-block per PRD §7; confirm each block before the next.
- Selenium + headed Chrome only; filesystem-first media; SQLite + sqlite-vec.
- No cloud AI/APIs in V1.

## License

Private / local use — add a license if you open-source later.
