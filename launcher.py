"""
Meme Engine entry point.

See PRD-meme-engine.md §7 Build Plan.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def project_root() -> Path:
    """Return the repository root (directory containing this file)."""
    return Path(__file__).resolve().parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="meme-engine",
        description="Local-first meme intelligence and automation (V1).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="meme-engine 0.5.0-block4",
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

    return parser


def cmd_status() -> int:
    root = project_root()
    print(f"Project root: {root}")
    print("Blocks complete: 0–4 (through jebzdzidy scraper)")
    print("Next: Block 5 (media sanitizer + validation).")
    return 0


def cmd_scrape_ninegag(
    persona: str | None,
    mode: str | None,
    limit: int | None,
    feed_mode: str | None,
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
    from modules.browser_manager.session_mode import BrowserSessionMode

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
