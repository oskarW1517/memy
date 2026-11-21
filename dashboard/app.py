"""Flask dashboard - Block 9 (interactive).

A local web UI over the pipeline database. Displays the same overview that
``python launcher.py status`` prints, plus scraped memes with media preview.
Also lets a human trigger every pipeline action from the browser: scrape,
sanitize, OCR, embed, dedupe, review, rank - each runs as a background job
whose log streams back to the page (see ``dashboard/jobs.py``).

Run from the project root:

    python -m dashboard.app            # http://127.0.0.1:5000
    python launcher.py dashboard       # same, via the launcher entry point
"""

from __future__ import annotations

import sys
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request, send_file

import dashboard.data as data
from dashboard.jobs import runner
from modules.utils.paths import get_project_root


def _resolve_media_path(raw: str) -> Path | None:
    """Resolve a stored media path to an existing file, else ``None``."""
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

    # ------------------------------------------------------------------
    # Interactive API routes (Block 9+)
    # ------------------------------------------------------------------

    @app.route("/api/run/<action>")
    def api_run(action: str):
        """Start a background pipeline job. Returns the job id."""
        import launcher

        actions = {
            "pipeline": lambda: launcher.cmd_pipeline(None),
            "sanitize": lambda: launcher.cmd_sanitize(None),
            "ocr": lambda: launcher.cmd_ocr(None),
            "embed": lambda: launcher.cmd_embed(None),
            "dedupe": lambda: launcher.cmd_dedupe(None),
            "review": lambda: launcher.cmd_review(None),
            "rank": lambda: launcher.cmd_rank(None),
            "scrape_9gag": lambda: launcher.cmd_scrape_ninegag(None, None, None, None),
            "scrape_jebzdzidy": lambda: launcher.cmd_scrape_jebzdzidy(None, None, None, None),
        }
        if action not in actions:
            return jsonify({"error": f"Unknown action: {action}"}), 400

        job = runner.start(action, actions[action])
        return jsonify({"job_id": job.id, "name": job.name})

    @app.route("/api/jobs")
    def api_jobs():
        """List all jobs with their status and log tail."""
        import dashboard.jobs as jmod

        jobs = []
        for jid, job in list(jmod.runner._jobs.items()):
            jobs.append({
                "id": job.id,
                "name": job.name,
                "status": job.status,
                "exit_code": job.exit_code,
                "log": job.log()[-3000:],
            })
        return jsonify(jobs)

    @app.route("/api/memes/<meme_id>", methods=["DELETE"])
    def api_delete_meme(meme_id: str):
        """Delete a meme and its pipeline state / embedding tasks."""
        from modules.database.connection import Database

        db = Database()
        try:
            row = db.connection.execute(
                "SELECT 1 FROM memes WHERE meme_id = ?", (meme_id,)
            ).fetchone()
            if row is None:
                return jsonify({"error": "not found"}), 404
            db.connection.execute("DELETE FROM memes WHERE meme_id = ?", (meme_id,))
            db.connection.commit()
        finally:
            db.close()
        return jsonify({"deleted": meme_id})

    @app.route("/api/memes/<meme_id>/duplicate_status", methods=["POST"])
    def api_set_duplicate_status(meme_id: str):
        """Set a meme's duplicate status (unique / exact_duplicate / variant)."""
        from modules.database.connection import Database
        from modules.database.meme_repository import MemeRepository

        status = request.json.get("status") if request.is_json else None
        valid = ("unique", "exact_duplicate", "variant", "needs_review")
        if status not in valid:
            return jsonify({"error": f"status must be one of {valid}"}), 400

        db = Database()
        try:
            repo = MemeRepository(db.connection)
            row = db.connection.execute(
                "SELECT 1 FROM memes WHERE meme_id = ?", (meme_id,)
            ).fetchone()
            if row is None:
                return jsonify({"error": "not found"}), 404
            repo.set_duplicate_status(meme_id, status)
            db.connection.commit()
        finally:
            db.close()
        return jsonify({"meme_id": meme_id, "duplicate_status": status})

    @app.route("/api/ranking")
    def api_ranking():
        """Return the top upload candidates with scores."""
        from modules.database.connection import Database
        from modules.ranking.config import load_ranking_config
        from modules.ranking.selector import select_upload_candidates

        config = load_ranking_config()
        db = Database()
        try:
            candidates = select_upload_candidates(db.connection, config)
        finally:
            db.close()
        return jsonify([
            {
                "meme_id": c.meme_id,
                "score": round(c.score, 4),
                "source_platform": c.source_platform,
                "detected_language": c.detected_language,
                "duplicate_status": c.duplicate_status,
                "likes_count": c.likes_count,
                "comments_count": c.comments_count,
            }
            for c in candidates
        ])

    return app


app = create_app()


if __name__ == "__main__":
    # Local-first, manual execution (PRD V1). Host on loopback only.
    app.run(host="127.0.0.1", port=5000, debug=True)
