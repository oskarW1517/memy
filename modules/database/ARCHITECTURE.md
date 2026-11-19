# Database layer (Block 1)

## Storage

| Store | Role |
| ----- | ---- |
| `memes` | PRD metadata rows; `embedding_id` set only after background embedding |
| `meme_pipeline_state` | `scrape → sanitize → ocr_complete → embedding_queued → embedding_ready` |
| `embedding_tasks` | Worker queue — enqueue after OCR, never during scrape |
| `meme_vectors` | **vec0** (sqlite-vec) or **vss0** (sqlite-vss) virtual table — native ANN |

**Not used:** `data/metadata/chromadb/` (deprecated; see `DEPRECATED.md`).

## Vector backends

1. **Primary:** `sqlite-vec` via `pip install sqlite-vec` and `sqlite_vec.load(conn)`.
2. **Fallback:** `sqlite-vss` if `MEME_ENGINE_VECTOR_BACKEND=sqlite-vss` or auto-load after vec fails.

Set `SQLITE_VSS_EXTENSION_PATH` to a built `vec0.dll` / vss extension if the pip package is unavailable.

## Windows migration if sqlite-vec fails

| Step | Action |
| ---- | ------ |
| 1 | Confirm non–Windows Store Python 3.12+ (`python -c "import sqlite3; print(sqlite3.sqlite_version)"`). |
| 2 | `pip install --upgrade sqlite-vec` |
| 3 | Try MSVC-built extension from [sqlite-vec releases](https://github.com/asg017/sqlite-vec/releases) with `SQLITE_VSS_EXTENSION_PATH` + `MEME_ENGINE_VECTOR_BACKEND=sqlite-vss` |
| 4 | Build extension from amalgamation (`sqlite-vec.c`) with MSVC on Windows |
| 5 | Last resort: WSL2 Linux venv (same repo, Linux sqlite-vec wheel) |

There is **no** JSON/blob brute-force similarity fallback in this codebase.

## Background workers

See `embedding_worker.py` — `EmbeddingWorker.run_once()` claims from `embedding_tasks`, runs CLIP (Block 7), writes `meme_vectors`.
