from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, abort, jsonify, render_template, request, send_file

import dashboard.data as data
from dashboard.activity_log import activity_log, install_logging_handler
from dashboard.jobs import runner
from modules.utils.paths import get_project_root




_ALLOWED_MEDIA_SUFFIXES = frozenset(
    {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".mp4", ".webm", ".mov", ".m4a"}
)

_LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "::1", "0::1")

def _resolve_media_path(raw: str) -> Path | None:
    path = Path(raw).expanduser()
    if path.suffix.lower() not in _ALLOWED_MEDIA_SUFFIXES:
        return None
    if not path.is_absolute():
        path = get_project_root() / path
    return path if path.is_file() else None

def is_blocked_cross_site_request(origin: str | None) -> bool:
    if not origin:
        return False
    parsed = urlparse(origin)
    host = parsed.hostname if parsed.hostname not in (None, "") else parsed.netloc
    return host.lower().strip("[]") not in _LOOPBACK_HOSTS

def dashboard_debug_enabled() -> bool:
    raw = os.environ.get("MEME_ENGINE_DASHBOARD_DEBUG", "").strip().lower()
    return raw in ("1", "true", "yes", "on")

def create_app() -> Flask:
    app = Flask(__name__)


    app.config["TEMPLATES_AUTO_RELOAD"] = True
    install_logging_handler()

    def render_dashboard(active_tab: str) -> str:
        overview = data.get_overview()
        initialized = bool(overview.get("initialized"))
        memes = data.list_memes(limit=50) if initialized else []
        duplicate_queue = data.get_duplicate_queue() if initialized else []
        pending_reviews = data.get_pending_reviews() if initialized else []
        alerts = data.get_alerts() if initialized else {"available": False, "total": 0}
        stages = overview.get("stages", [])
        max_count = max((count for _, count in stages), default=0)
        return render_template(
            "index.html",
            overview=overview,
            memes=memes,
            duplicate_queue=duplicate_queue,
            pending_reviews=pending_reviews,
            alerts=alerts,
            media_candidates=data.media_candidates,
            max_count=max_count,
            log=activity_log.tail(limit=250),
            default_tab=active_tab,
        )

    @app.route("/")
    def index() -> str:
        return render_dashboard("panel-overview")

    @app.route("/log")
    def log_view() -> str:
        return render_dashboard("panel-log")

    @app.route("/media/<path:meme_id>")
    def media(meme_id: str):
        meme = data.get_meme(meme_id)
        if meme is None:
            abort(404)
        for candidate in data.media_candidates(meme):
            resolved = _resolve_media_path(candidate)
            if resolved is not None:
                return send_file(resolved)
        abort(404)

    @app.route("/api/run/<action>")
    def api_run(action: str):
        import launcher

        if is_blocked_cross_site_request(request.headers.get("Origin")):
            return jsonify({"error": "cross-site request blocked"}), 403

        actions = {
            "pipeline": lambda: launcher.cmd_pipeline(None),
            "sanitize": lambda: launcher.cmd_sanitize(None),
            "ocr": lambda: launcher.cmd_ocr(None),
            "embed": lambda: launcher.cmd_embed(None),
            "dedupe": lambda: launcher.cmd_dedupe(None),
            "review": lambda: launcher.cmd_review(None),
            "rank": lambda: launcher.cmd_rank(None),
            "scrape_9gag": lambda: launcher.cmd_scrape_ninegag(None, None, None, None, interactive=False),
            "scrape_jebzdzidy": lambda: launcher.cmd_scrape_jebzdzidy(None, None, None, None, interactive=False),
        }
        if action not in actions:
            return jsonify({"error": f"Unknown action: {action}"}), 400

        try:
            job = runner.start(action, actions[action])
        except RuntimeError as exc:
            return jsonify({"error": str(exc)}), 409
        return jsonify({"job_id": job.id, "name": job.name})

    @app.route("/api/jobs")
    def api_jobs():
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

    @app.route("/api/log")
    def api_log():
        limit = request.args.get("limit", default=200, type=int)
        after = request.args.get("after", default=0, type=int)
        level = request.args.get("level")
        query = request.args.get("q")
        return jsonify(activity_log.tail(limit=limit, after=after, level=level, query=query))

    @app.route("/api/memes/<meme_id>", methods=["DELETE"])
    def api_delete_meme(meme_id: str):
        from modules.database.connection import Database

        if is_blocked_cross_site_request(request.headers.get("Origin")):
            return jsonify({"error": "cross-site request blocked"}), 403

        db = Database()
        try:
            row = db.connection.execute(
                "SELECT 1 FROM memes WHERE meme_id = ?", (meme_id,)
            ).fetchone()
            if row is None:
                return jsonify({"error": "not found"}), 404
            db.connection.execute(
                "DELETE FROM meme_vectors WHERE meme_id = ?", (meme_id,)
            )
            db.connection.execute("DELETE FROM memes WHERE meme_id = ?", (meme_id,))
            db.connection.commit()
        finally:
            db.close()
        activity_log.record(f"deleted meme {meme_id}", source="dashboard", level="WARN")
        return jsonify({"deleted": meme_id})

    @app.route("/api/memes/<meme_id>/duplicate_status", methods=["POST"])
    def api_set_duplicate_status(meme_id: str):
        from modules.database.connection import Database
        from modules.database.meme_repository import MemeRepository

        if is_blocked_cross_site_request(request.headers.get("Origin")):
            return jsonify({"error": "cross-site request blocked"}), 403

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
        activity_log.record(
            f"{meme_id} duplicate_status -> {status}", source="dashboard"
        )
        return jsonify({"meme_id": meme_id, "duplicate_status": status})

    @app.route("/api/ranking")
    def api_ranking():
        from modules.database.connection import Database
        from modules.ranking.config import load_ranking_config
        from modules.ranking.selector import select_upload_candidates

        config = load_ranking_config()
        db = Database()
        try:
            candidates = select_upload_candidates(db.connection, config)
            if candidates:
                ids = [c.meme_id for c in candidates]
                placeholders = ",".join(["?"] * len(ids))
                rows = db.connection.execute(
                    "SELECT meme_id, media_type FROM memes WHERE meme_id IN ({})".format(
                        placeholders
                    ),
                    ids,
                ).fetchall()
            else:
                rows = []
        finally:
            db.close()

        def _media_kind(meme_id: str) -> str | None:
            row = next((r for r in rows if r["meme_id"] == meme_id), None)
            media_type = (row["media_type"] or "").lower() if row else ""
            if "video" in media_type:
                return "video"
            if "image" in media_type:
                return "image"
            return None

        return jsonify([
            {
                "meme_id": c.meme_id,
                "score": round(c.score, 4),
                "source_platform": c.source_platform,
                "detected_language": c.detected_language,
                "duplicate_status": c.duplicate_status,
                "likes_count": c.likes_count,
                "comments_count": c.comments_count,
                "media_kind": _media_kind(c.meme_id),
            }
            for c in candidates
        ])

    return app

app = create_app()

if __name__ == "__main__":


    app.run(
        host="127.0.0.1",
        port=5000,
        debug=dashboard_debug_enabled(),
    )
