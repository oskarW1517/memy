from __future__ import annotations

import argparse
import sys
from pathlib import Path

def project_root() -> Path:
    return Path(__file__).resolve().parent

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="meme-engine",
        description="Local-first meme intelligence and automation (V1).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="meme-engine 0.9.0-block9",
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("status", help="Show project paths and module readiness.")

    db = sub.add_parser("db", help="Database commands (Block 1).")
    db_sub = db.add_subparsers(dest="db_command")
    db_sub.add_parser("init", help="Create/migrate SQLite schema and vector tables.")
    db_sub.add_parser("status", help="Show DB path and vector backend info.")

    browser = sub.add_parser("browser", help="Browser manager commands (Block 2).")
    browser_sub = browser.add_subparsers(dest="browser_command")

    check = browser_sub.add_parser(
        "check-lock", help="Scan Chrome profile for lock files."
    )
    check.add_argument("persona_id", help="Persona id, e.g. persona-1")
    check.add_argument(
        "--mode",
        choices=("authenticated", "anonymous"),
        default="authenticated",
    )

    paths = browser_sub.add_parser(
        "paths", help="Show Chrome user-data-dir paths for a persona."
    )
    paths.add_argument("persona_id")
    paths.add_argument(
        "--mode",
        choices=("authenticated", "anonymous", "both"),
        default="both",
    )

    login = browser_sub.add_parser(
        "login",
        help="Open headed Chrome for manual login / cookie acceptance (cookies persist in profile).",
    )
    login.add_argument("persona_id")
    login.add_argument(
        "--mode",
        choices=("authenticated", "anonymous"),
        default="authenticated",
    )
    login.add_argument(
        "--url",
        default=None,
        help="Start URL (default: platform login page).",
    )

    scrape = sub.add_parser("scrape", help="Scraper commands (Block 3+).")
    scrape_sub = scrape.add_subparsers(dest="scrape_command")
    ninegag = scrape_sub.add_parser("9gag", help="Scrape 9gag trending feed.")
    ninegag.add_argument(
        "--persona",
        default=None,
        help="Persona id (default: from inputs/scrape_targets.json).",
    )
    ninegag.add_argument(
        "--mode",
        choices=("authenticated", "anonymous"),
        default=None,
        help="Browsing mode (default: authenticated).",
    )
    ninegag.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Max posts (default: from inputs/scrape_targets.json).",
    )
    ninegag.add_argument(
        "--feed-mode",
        default=None,
        help="Feed key, e.g. top_weekly / trending (default: from config).",
    )

    jebzdzidy = scrape_sub.add_parser("jebzdzidy", help="Scrape jbzd.com.pl feed.")
    jebzdzidy.add_argument("--persona", default=None)
    jebzdzidy.add_argument(
        "--mode",
        choices=("authenticated", "anonymous"),
        default=None,
    )
    jebzdzidy.add_argument("--limit", type=int, default=None)
    jebzdzidy.add_argument("--feed-mode", default=None)

    sanitize = sub.add_parser(
        "sanitize", help="Sanitize scraped media (Block 5): EXIF strip + validation."
    )
    sanitize.add_argument(
        "--platform",
        default=None,
        help="Only process one platform (e.g. 9gag, jebzdzidy). Default: all.",
    )

    ocr = sub.add_parser(
        "ocr", help="Run OCR + language detection on sanitized media (Block 6)."
    )
    ocr.add_argument(
        "--platform",
        default=None,
        help="Only process one platform (e.g. 9gag, jebzdzidy). Default: all.",
    )

    nsfw = sub.add_parser(
        "nsfw", help="Classify NSFW from caption/OCR text and filter uploads."
    )
    nsfw.add_argument(
        "--platform",
        default=None,
        help="Only process one platform (e.g. 9gag, jebzdzidy). Default: all.",
    )
    nsfw.add_argument(
        "--set",
        dest="nsfw_set_id",
        metavar="MEME_ID",
        default=None,
        help="Manually mark a meme as NSFW (human override).",
    )
    nsfw.add_argument(
        "--clear",
        dest="nsfw_clear_id",
        metavar="MEME_ID",
        default=None,
        help="Manually clear the NSFW flag on a meme (human override).",
    )
    nsfw.add_argument(
        "--force",
        action="store_true",
        help="Reclassify memes that already have an NSFW decision.",
    )

    embed = sub.add_parser(
        "embed", help="Generate CLIP embeddings for OCR-complete memes (Block 7)."
    )
    embed.add_argument(
        "--platform",
        default=None,
        help="Only process one platform (e.g. 9gag, jebzdzidy). Default: all.",
    )

    dedupe = sub.add_parser(
        "dedupe", help="Classify duplicates from stored CLIP vectors (Block 7)."
    )
    dedupe.add_argument(
        "--platform",
        default=None,
        help="Only scan one platform (e.g. 9gag, jebzdzidy). Default: all.",
    )

    review = sub.add_parser(
        "review",
        help="Interactive duplicate review for needs_review memes (Block 8).",
    )
    review.add_argument(
        "--platform",
        default=None,
        help="Only review one platform (e.g. 9gag, jebzdzidy). Default: all.",
    )

    pipeline = sub.add_parser(
        "pipeline",
        help="Run the full post-scrape pipeline: sanitize -> ocr -> nsfw -> embed -> dedupe.",
    )
    pipeline.add_argument(
        "--platform",
        default=None,
        help="Only process one platform (e.g. 9gag, jebzdzidy). Default: all.",
    )

    rank = sub.add_parser(
        "rank",
        help="Score and rank upload candidates from the DB (Block 10).",
    )
    rank.add_argument(
        "--platform",
        default=None,
        help="Only rank memes from one platform (e.g. 9gag, jebzdzidy). Default: all.",
    )

    dashboard = sub.add_parser(
        "dashboard",
        help="Run the Flask dashboard (Block 9) on a local port.",
    )
    dashboard.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Port to listen on (default: 5000). Loopback only.",
    )

    return parser

def cmd_status() -> int:
    root = project_root()
    print(f"Project root: {root}")
    print(
        "Blocks complete: 0–10 (through ranking engine)"
    )
    print("Next: V2 roadmap (upload automation, scheduler).")

    from modules.database.config import load_database_config

    config = load_database_config()
    if not config.db_path.is_file():
        print("\nDatabase: not initialized (run: python launcher.py db init)")
        return 0

    from modules.database.connection import Database

    db = Database()
    try:
        conn = db.connection
        stages = {
            row["stage"]: row["c"]
            for row in conn.execute(
                "SELECT stage, COUNT(*) AS c FROM meme_pipeline_state GROUP BY stage"
            )
        }
        dupes = {
            row["duplicate_status"]: row["c"]
            for row in conn.execute(
                "SELECT duplicate_status, COUNT(*) AS c FROM memes GROUP BY duplicate_status"
            )
        }
        pending = conn.execute(
            "SELECT COUNT(*) AS c FROM embedding_tasks WHERE status = 'pending'"
        ).fetchone()["c"]
        collections = conn.execute("SELECT COUNT(*) AS c FROM collections").fetchone()[
            "c"
        ]
        nsfw = conn.execute(
            "SELECT COUNT(*) AS c FROM memes WHERE nsfw_flag = 1"
        ).fetchone()["c"]
    finally:
        db.close()

    print("\nPipeline overview:")
    for stage in (
        "scraped",
        "sanitized",
        "ocr_complete",
        "embedding_queued",
        "embedding_ready",
    ):
        if stages.get(stage):
            print(f"  {stage}: {stages[stage]}")
    print(f"  pending embedding tasks: {pending}")

    print("Duplicate status:")
    for status in ("unique", "exact_duplicate", "variant", "needs_review"):
        if dupes.get(status):
            print(f"  {status}: {dupes[status]}")

    print(
        f"\nReview queue (python launcher.py review): {dupes.get('needs_review', 0)}"
    )
    print(f"Collections: {collections}")
    print(f"NSFW flagged: {nsfw}")
    return 0

def cmd_dashboard(port: int) -> int:
    from dashboard.app import create_app

    app = create_app()
    url = f"http://127.0.0.1:{port}"
    print(f"Meme Engine dashboard (read-only): {url}")
    print("Local-first, loopback only. Press Ctrl+C to stop.")
    app.run(host="127.0.0.1", port=port, debug=False)
    return 0

def cmd_scrape_ninegag(
    persona: str | None,
    mode: str | None,
    limit: int | None,
    feed_mode: str | None,
    interactive: bool = True,
) -> int:
    from modules.browser_manager.session_mode import BrowserSessionMode
    from modules.scraper.context import ScrapeContext, ScraperPurpose
    from modules.scraper.ninegag import NineGagScraper
    from modules.scraper.scrape_config import get_target_for_platform

    target = get_target_for_platform("9gag")
    if target is None:
        print("No enabled 9gag target in inputs/scrape_targets.json")
        return 1

    from dataclasses import replace

    persona_id = persona or target.persona_id
    session_mode = BrowserSessionMode(mode or "authenticated")
    effective_limit = limit if limit is not None else target.limit
    effective_mode = feed_mode or target.mode

    context = ScrapeContext(
        platform="9gag",
        persona_id=persona_id,
        mode=session_mode,
        purpose=ScraperPurpose.SCRAPE,
        interactive=interactive,
    )
    target = replace(
        target,
        mode=effective_mode,
        limit=effective_limit,
        persona_id=persona_id,
    )

    print(
        f"Scraping 9gag: persona={persona_id} mode={session_mode.value} "
        f"feed={effective_mode} limit={effective_limit}"
    )
    result = NineGagScraper().run(context, target)
    print(
        f"Done: collected={result.collected} skipped={result.skipped_existing} "
        f"failed={result.failed}"
    )
    return 0 if result.failed == 0 else 2

def cmd_scrape_jebzdzidy(
    persona: str | None,
    mode: str | None,
    limit: int | None,
    feed_mode: str | None,
    interactive: bool = True,
) -> int:
    from dataclasses import replace

    from modules.browser_manager.session_mode import BrowserSessionMode
    from modules.scraper.context import ScrapeContext, ScraperPurpose
    from modules.scraper.jebzdzidy import JebzdzidyScraper
    from modules.scraper.scrape_config import get_target_for_platform

    target = get_target_for_platform("jebzdzidy")
    if target is None:
        print("No enabled jebzdzidy target in inputs/scrape_targets.json")
        return 1

    persona_id = persona or target.persona_id
    session_mode = BrowserSessionMode(mode or "anonymous")
    effective_limit = limit if limit is not None else target.limit
    effective_mode = feed_mode or target.mode

    context = ScrapeContext(
        platform="jebzdzidy",
        persona_id=persona_id,
        mode=session_mode,
        purpose=ScraperPurpose.SCRAPE,
        interactive=interactive,
    )
    target = replace(
        target,
        mode=effective_mode,
        limit=effective_limit,
        persona_id=persona_id,
    )

    print(
        f"Scraping jebzdzidy: persona={persona_id} mode={session_mode.value} "
        f"feed={effective_mode} limit={effective_limit} (canonical: jbzd.com.pl)"
    )
    result = JebzdzidyScraper().run(context, target)
    print(
        f"Done: collected={result.collected} skipped={result.skipped_existing} "
        f"gated={result.skipped_gated} failed={result.failed}"
    )
    return 0 if result.failed == 0 else 2

def cmd_sanitize(platform: str | None) -> int:
    from modules.database.connection import Database
    from modules.database.meme_repository import MemeRepository
    from modules.database.pipeline import PipelineStage
    from modules.scraper.media.sanitizer import sanitize_meme
    from modules.utils.paths import data_dir

    db = Database()
    try:
        repo = MemeRepository(db.connection)
        query = """
            SELECT m.* FROM memes m
            JOIN meme_pipeline_state ps ON ps.meme_id = m.meme_id
            WHERE ps.stage = ? AND m.local_file_path IS NOT NULL
        """
        params: list[str] = [PipelineStage.SCRAPED.value]
        if platform:
            query += " AND m.source_platform = ?"
            params.append(platform)

        rows = db.connection.execute(query, params).fetchall()
        if not rows:
            scope = f" (platform={platform})" if platform else ""
            print(f"No memes at stage 'scraped'{scope} to sanitize.")
            return 0

        sanitized_root = data_dir("media", "sanitized")
        counts = {"sanitized": 0, "failed": 0}
        for row in rows:
            result = sanitize_meme(row, sanitized_root=sanitized_root)
            if result.ok and result.sanitized_path is not None:
                repo.set_sanitized_path(result.meme_id, str(result.sanitized_path))
                repo.set_pipeline_stage(
                    result.meme_id, PipelineStage.SANITIZED
                )
                counts["sanitized"] += 1
                print(f"  sanitized: {result.meme_id} -> {result.sanitized_path}")
            else:
                repo.set_pipeline_failure(
                    result.meme_id,
                    PipelineStage.SANITIZED,
                    result.reason or "unknown sanitization failure",
                )
                counts["failed"] += 1
                print(f"  FAILED:    {result.meme_id}: {result.reason}")

        db.connection.commit()
        print(
            f"Done: sanitized={counts['sanitized']} failed={counts['failed']}"
        )
        return 0 if counts["failed"] == 0 else 2
    finally:
        db.close()

def _ensure_utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

def cmd_ocr(platform: str | None = None) -> int:
    from modules.database.connection import Database
    from modules.database.meme_repository import MemeRepository
    from modules.database.pipeline import PipelineStage
    from modules.ocr.engine import available_engines
    from modules.ocr.processor import process_meme_ocr

    _ensure_utf8_console()
    engines = available_engines()
    if not engines:
        print(
            "No OCR engine available. Install one of:\n"
            "  pip install easyocr          (primary)\n"
            "  pip install pytesseract      (fallback; needs Tesseract binary)"
        )
        return 1

    db = Database()
    try:
        repo = MemeRepository(db.connection)
        query = """
            SELECT m.* FROM memes m
            JOIN meme_pipeline_state ps ON ps.meme_id = m.meme_id
            WHERE ps.stage = ? AND (m.sanitized_file_path IS NOT NULL
                                     OR m.local_file_path IS NOT NULL)
        """
        params: list[str] = [PipelineStage.SANITIZED.value]
        if platform:
            query += " AND m.source_platform = ?"
            params.append(platform)

        rows = db.connection.execute(query, params).fetchall()
        if not rows:
            scope = f" (platform={platform})" if platform else ""
            print(f"No memes at stage 'sanitized'{scope} to OCR.")
            return 0

        counts = {"ocr": 0, "failed": 0}
        for row in rows:
            result = process_meme_ocr(row)
            if result.ok:
                repo.set_ocr_result(
                    result.meme_id,
                    result.text,
                    result.language,
                    result.confidence,
                )
                repo.set_pipeline_stage(result.meme_id, PipelineStage.OCR_COMPLETE)
                counts["ocr"] += 1
                print(
                    f"  ocr: {result.meme_id} engine={result.engine} "
                    f"lang={result.language} text={_shorten(result.text)}"
                )
            else:
                repo.set_pipeline_failure(
                    result.meme_id,
                    PipelineStage.SANITIZED,
                    result.reason or "unknown OCR failure",
                )
                counts["failed"] += 1
                print(f"  FAILED:    {result.meme_id}: {result.reason}")

        db.connection.commit()
        print(f"Done: ocr={counts['ocr']} failed={counts['failed']}")
        return 0 if counts["failed"] == 0 else 2
    finally:
        db.close()

def cmd_nsfw(
    platform: str | None = None,
    set_id: str | None = None,
    clear_id: str | None = None,
    force: bool = False,
) -> int:
    from modules.analyzer.nsfw import apply_nsfw, classify_pending, human_result
    from modules.database.connection import Database
    from modules.database.meme_repository import MemeRepository

    db = Database()
    try:
        repo = MemeRepository(db.connection)
        if set_id or clear_id:
            target = set_id or clear_id
            row = db.connection.execute(
                "SELECT meme_id FROM memes WHERE meme_id = ?", (target,)
            ).fetchone()
            if row is None:
                print(f"Meme not found: {target}")
                return 1
            result = human_result(target, nsfw=set_id is not None)
            apply_nsfw(repo, result)
            db.connection.commit()
            label = "NSFW" if set_id else "clean"
            print(f"{target} marked as {label} (source=human)")
            return 0

        results = classify_pending(
            db.connection, repo, platform=platform, force=force
        )
        db.connection.commit()
        flagged = sum(1 for r in results if r.nsfw)
        for r in results:
            label = "NSFW" if r.nsfw else "clean"
            print(f"  nsfw: {r.meme_id} -> {label} (conf={r.confidence:.2f})")
        print(f"Done: classified={len(results)} flagged_nsfw={flagged}")
        return 0
    finally:
        db.close()

def cmd_embed(platform: str | None = None) -> int:
    from pathlib import Path

    from modules.database.connection import Database
    from modules.database.embedding_queue import EmbeddingTaskQueue
    from modules.database.embedding_worker import EmbeddingWorker
    from modules.database.meme_repository import MemeRepository
    from modules.embeddings.clip import ClipImageEmbedder, EmbeddingError

    _ensure_utf8_console()

    db = Database()
    try:
        repo = MemeRepository(db.connection)
        queue = EmbeddingTaskQueue(db.connection)

        sql = """
            SELECT m.meme_id FROM memes m
            JOIN meme_pipeline_state ps ON ps.meme_id = m.meme_id
            WHERE ps.stage = 'ocr_complete'
        """
        params: list[object] = []
        if platform:
            sql += " AND m.source_platform = ?"
            params.append(platform)

        rows = db.connection.execute(sql, params).fetchall()
        for row in rows:
            queue.enqueue_for_meme(str(row["meme_id"]))
        db.connection.commit()
        print(
            f"Enqueued {len(rows)} embedding task(s) from stage 'ocr_complete'."
        )

        embedder = ClipImageEmbedder()
        last_embedded: dict[str, str] = {}

        def embed_fn(meme_id: str) -> list[float]:
            meme = repo.get_meme(meme_id)
            if meme is None:
                raise EmbeddingError(f"meme not found: {meme_id}")
            for key in ("sanitized_file_path", "local_file_path"):
                value = meme[key]
                if value and Path(str(value)).is_file():
                    last_embedded["id"] = meme_id
                    return embedder.embed_image(Path(str(value)))
            raise EmbeddingError(f"no local media file found for {meme_id}")

        worker = EmbeddingWorker(db, embed_fn)
        processed = 0
        failed: list[tuple[str, str]] = []
        while True:
            try:
                if not worker.run_once():
                    break
                processed += 1
                print(f"embedded: {last_embedded.get('id', '?')}")
            except Exception as exc:
                row = db.connection.execute(
                    """
                    SELECT task_id, meme_id, retry_count, max_attempts
                    FROM embedding_tasks
                    WHERE status = 'failed'
                    ORDER BY completed_at DESC LIMIT 1
                    """
                ).fetchone()
                if (
                    row is None
                    or int(row["retry_count"]) >= int(row["max_attempts"])
                ):
                    failed.append(
                        (str(row["meme_id"]) if row else "?", str(exc))
                    )
                    continue
                queue.requeue_failed(str(row["task_id"]))

        print(f"Done: embedded={processed} failed={len(failed)}")
        for meme_id, reason in failed:
            print(f"FAILED: {meme_id}: {reason}")
        return 0 if not failed else 2
    finally:
        db.close()

def cmd_pipeline(platform: str | None = None) -> int:
    stages = (
        ("sanitize", cmd_sanitize),
        ("ocr", cmd_ocr),
        ("nsfw", cmd_nsfw),
        ("embed", cmd_embed),
        ("dedupe", cmd_dedupe),
    )
    results: dict[str, int] = {}
    for name, fn in stages:
        print(f"\n=== pipeline stage: {name} ===")
        results[name] = fn(platform)

    failed = [name for name, rc in results.items() if rc != 0]
    print("\nPipeline summary:")
    for name, rc in results.items():
        mark = "ok" if rc == 0 else f"FAILED (rc={rc})"
        print(f"  {name}: {mark}")
    return 1 if failed else 0

def cmd_rank(platform: str | None = None) -> int:
    from modules.database.connection import Database
    from modules.ranking.config import load_ranking_config
    from modules.ranking.selector import select_upload_candidates

    config = load_ranking_config()
    db = Database()
    try:
        candidates = select_upload_candidates(db.connection, config, platform=platform)
        if not candidates:
            print("No ranking candidates found.")
            return 0
        scope = f" ({platform})" if platform else ""
        print(f"Top {len(candidates)} upload candidate(s){scope}:")
        for i, c in enumerate(candidates, start=1):
            likes = "n/a" if c.likes_count is None else str(c.likes_count)
            comments = "n/a" if c.comments_count is None else str(c.comments_count)
            print(
                f"{i}. score={c.score:.3f} {c.meme_id} "
                f"[{c.source_platform}] lang={c.detected_language or '?'} "
                f"dup={c.duplicate_status} likes={likes} comments={comments}"
            )
        return 0
    finally:
        db.close()

def cmd_dedupe(platform: str | None = None) -> int:
    from modules.database.connection import Database
    from modules.database.embedding_repository import EmbeddingRepository
    from modules.database.meme_repository import MemeRepository
    from modules.dedup.engine import run_duplicate_scan

    db = Database()
    try:
        vector_repo = EmbeddingRepository(db.connection, db.vector_extension)
        repo = MemeRepository(db.connection)
        counts = run_duplicate_scan(
            db.connection, vector_repo, repo, platform=platform
        )
        total = sum(counts.values())
        print(f"Scanned {total} embedding_ready meme(s).")
        for status in ("exact_duplicate", "variant", "needs_review"):
            if counts[status]:
                print(f"{status}: {counts[status]}")
        print(f"unique: {counts['unique']}")
    finally:
        db.close()
    return 0

def cmd_review(platform: str | None = None) -> int:
    from modules.database.collection_repository import CollectionRepository
    from modules.database.connection import Database
    from modules.database.embedding_repository import EmbeddingRepository
    from modules.database.meme_repository import MemeRepository
    from modules.hitl.review import run_duplicate_review

    db = Database()
    try:
        vector_repo = EmbeddingRepository(db.connection, db.vector_extension)
        repo = MemeRepository(db.connection)
        collections = CollectionRepository(db.connection)
        counts = run_duplicate_review(
            db.connection, vector_repo, repo, collections, platform=platform
        )
        print("Review summary:")
        for key in (
            "exact_duplicate",
            "variant",
            "unique",
            "create_collection",
            "skipped",
        ):
            if counts[key]:
                print(f"  {key}: {counts[key]}")
    finally:
        db.close()
    return 0

def _shorten(text: str | None, limit: int = 60) -> str:
    text = (text or "").replace("\n", " ").strip()
    if len(text) <= limit:
        return f'"{text}"'
    return f'"{text[:limit]}…"'

def _parse_browser_mode(raw: str):
    from modules.browser_manager.session_mode import BrowserSessionMode

    return BrowserSessionMode(raw)

def cmd_browser_check_lock(persona_id: str, mode: str) -> int:
    from modules.browser_manager.profile_lock import format_lock_report, scan_profile_locks

    session_mode = _parse_browser_mode(mode)
    report = scan_profile_locks(persona_id, session_mode)
    if not report.is_locked:
        print(f"No lock files found for {persona_id} ({session_mode.value}).")
        return 0
    print(format_lock_report(report))
    return 1

def cmd_browser_paths(persona_id: str, mode: str) -> int:
    from modules.browser_manager.persona import chrome_user_data_dir
    from modules.browser_manager.session_mode import BrowserSessionMode

    modes = (
        [BrowserSessionMode.AUTHENTICATED, BrowserSessionMode.ANONYMOUS]
        if mode == "both"
        else [_parse_browser_mode(mode)]
    )
    for session_mode in modes:
        path = chrome_user_data_dir(persona_id, session_mode)
        print(f"{session_mode.value}: {path}")
    return 0

def cmd_browser_login(persona_id: str, mode: str, url: str | None) -> int:
    from modules.browser_manager.login_session import run_login_session

    session_mode = _parse_browser_mode(mode)
    start_url = url or "https://9gag.com/login"
    ok = run_login_session(persona_id, session_mode, start_url)
    return 0 if ok else 1

def cmd_db_init() -> int:
    from modules.database.connection import Database

    db = Database()
    print(f"Database initialized: {db.db_path}")
    print(f"Vector backend: {db.vector_extension.kind.value}")
    if db.vector_extension.version:
        print(f"Extension version: {db.vector_extension.version}")
    db.close()
    return 0

def cmd_db_status() -> int:
    from modules.database.config import load_database_config
    from modules.database.connection import Database

    config = load_database_config()
    exists = config.db_path.is_file()
    print(f"Configured DB path: {config.db_path}")
    print(f"Database file exists: {exists}")
    print(f"CLIP dimensions: {config.clip_embedding_dimensions}")
    print(f"Vector backend preference: {config.vector_backend}")

    if not exists:
        print("Run: python launcher.py db init")
        return 0

    db = Database()
    print(f"Loaded vector backend: {db.vector_extension.kind.value}")
    if db.vector_extension.version:
        print(f"Extension version: {db.vector_extension.version}")
    row = db.connection.execute(
        "SELECT COUNT(*) AS c FROM memes"
    ).fetchone()
    pending = db.connection.execute(
        """
        SELECT COUNT(*) AS c FROM embedding_tasks WHERE status = 'pending'
        """
    ).fetchone()
    print(f"Memes: {row['c'] if row else 0}")
    print(f"Pending embedding tasks: {pending['c'] if pending else 0}")
    db.close()
    return 0

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    if args.command == "status":
        return cmd_status()

    if args.command == "sanitize":
        return cmd_sanitize(args.platform)

    if args.command == "ocr":
        return cmd_ocr(args.platform)

    if args.command == "nsfw":
        return cmd_nsfw(
            args.platform,
            set_id=args.nsfw_set_id,
            clear_id=args.nsfw_clear_id,
            force=args.force,
        )

    if args.command == "embed":
        return cmd_embed(args.platform)

    if args.command == "dedupe":
        return cmd_dedupe(args.platform)

    if args.command == "review":
        return cmd_review(args.platform)

    if args.command == "pipeline":
        return cmd_pipeline(args.platform)

    if args.command == "rank":
        return cmd_rank(args.platform)

    if args.command == "dashboard":
        return cmd_dashboard(args.port)

    if args.command == "db":
        if args.db_command == "init":
            return cmd_db_init()
        if args.db_command == "status":
            return cmd_db_status()
        parser.error("db subcommand required: init | status")

    if args.command == "browser":
        if args.browser_command == "check-lock":
            return cmd_browser_check_lock(args.persona_id, args.mode)
        if args.browser_command == "paths":
            return cmd_browser_paths(args.persona_id, args.mode)
        if args.browser_command == "login":
            return cmd_browser_login(args.persona_id, args.mode, args.url)
        parser.error("browser subcommand required: check-lock | paths | login")

    if args.command == "scrape":
        if args.scrape_command == "9gag":
            return cmd_scrape_ninegag(
                args.persona, args.mode, args.limit, args.feed_mode
            )
        if args.scrape_command == "jebzdzidy":
            return cmd_scrape_jebzdzidy(
                args.persona, args.mode, args.limit, args.feed_mode
            )
        parser.error("scrape subcommand required: 9gag | jebzdzidy")

    parser.error(f"Unknown command: {args.command}")
    return 1

if __name__ == "__main__":
    sys.exit(main())
