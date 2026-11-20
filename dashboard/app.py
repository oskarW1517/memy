"""
Flask dashboard — Block 9.

A simple, read-only web UI over the pipeline database. It displays the same
overview that ``python launcher.py status`` prints (pipeline funnel, duplicate
breakdown, review queue, collections) plus the scraped memes themselves with a
media preview — i.e. it "displays scrape data" per PRD §7 Block 9.

Run from the project root:

    python -m dashboard.app            # http://127.0.0.1:5000
    python launcher.py dashboard       # same, via the launcher entry point

The app is read-only: it never mutates the database or ``inputs/``.
"""

from __future__ import annotations

from pathlib import Path

from flask import Flask, abort, render_template, send_file

import dashboard.data as data
from modules.utils.paths import get_project_root


def _resolve_media_path(raw: str) -> Path | None:
    """Resolve a stored media path to an existing file, else ``None``.

    Stored paths are absolute in production; relative paths (if any) are
    resolved against the project root. Only files that actually exist are
    returned so callers can fall through to the next candidate.
    """
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = get_project_root() / path
    return path if path.is_file() else None


def create_app() -> Flask:
    """Application factory (keeps the app importable and testable)."""
    app = Flask(__name__)

    @app.route("/")
    def index() -> str:
        overview = data.get_overview()
        memes = data.list_memes(limit=50) if overview.get("initialized") else []
        # Widest funnel bar, so the template can scale the others to 100%.
        stages = overview.get("stages", [])
        max_count = max((count for _, count in stages), default=0)
        return render_template(
            "index.html",
            overview=overview,
            memes=memes,
            media_candidates=data.media_candidates,
            max_count=max_count,
        )

    @app.route("/media/<path:meme_id>")
    def media(meme_id: str):
        """Serve a meme's preview file. Lookup is by DB id (no path input)."""
        meme = data.get_meme(meme_id)
        if meme is None:
            abort(404)
        for candidate in data.media_candidates(meme):
            resolved = _resolve_media_path(candidate)
            if resolved is not None:
                return send_file(resolved)
        abort(404)

    return app


app = create_app()


if __name__ == "__main__":
    # Local-first, manual execution (PRD V1). Host on loopback only.
    app.run(host="127.0.0.1", port=5000, debug=True)

