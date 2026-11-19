"""Live end-to-end pipeline smoke test (no browser, no dashboard).

Seeds synthetic 'smoketest' memes into the REAL database at stage 'scraped',
runs ``python launcher.py pipeline --platform smoketest`` through the real
CLI, verifies that every stage advanced and dedupe classified the twin pair,
then cleans up all smoke rows/files. Safe to re-run (idempotent).

Usage:  venv\\Scripts\\python.exe stage-notes\\_smoke_pipeline_e2e.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / "venv" / "Scripts" / "python.exe"
PLATFORM = "smoketest"
MEME_IDS = ("smoke-a", "smoke-b", "smoke-c")

sys.path.insert(0, str(ROOT))


def _make_image(path: Path, color: tuple[int, int, int], label: str) -> None:
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (320, 160), color=color)
    draw = ImageDraw.Draw(img)
    try:
        from PIL import ImageFont

        font = ImageFont.load_default(size=48)
    except TypeError:  # Pillow < 10.1
        from PIL import ImageFont

        font = ImageFont.load_default()
    draw.text((20, 50), label, fill="white", font=font)
    img.save(path, "PNG")


def _delete_smoke_rows(conn) -> None:
    for mid in MEME_IDS:
        conn.execute("DELETE FROM meme_vectors WHERE meme_id = ?", (mid,))
        conn.execute("DELETE FROM embedding_tasks WHERE meme_id = ?", (mid,))
        conn.execute(
            "DELETE FROM meme_pipeline_state WHERE meme_id = ?", (mid,)
        )
        conn.execute("DELETE FROM memes WHERE meme_id = ?", (mid,))
    conn.commit()


def main() -> int:
    from modules.database.connection import Database
    from modules.database.meme_repository import MemeRepository
    from modules.database.models import MemeRecord
    from modules.database.pipeline import PipelineStage

    # --- seed synthetic scraped media --------------------------------------
    db = Database()
    try:
        conn = db.connection
        repo = MemeRepository(conn)
        _delete_smoke_rows(conn)  # idempotent re-runs

        scraped_root = ROOT / "data" / "media" / "scraped" / PLATFORM
        scraped_root.mkdir(parents=True, exist_ok=True)
        specs = [
            ("smoke-a", (200, 30, 30), "MEME"),
            ("smoke-b", (200, 30, 30), "MEME"),  # identical twin of smoke-a
            ("smoke-c", (30, 160, 30), "OTHER"),  # visually distinct
        ]
        for i, (mid, color, label) in enumerate(specs):
            local = scraped_root / f"{mid}.png"
            _make_image(local, color, label)
            repo.insert_meme(
                MemeRecord(
                    meme_id=mid,
                    source_platform=PLATFORM,
                    local_file_path=str(local),
                    media_type="image",
                    mime_type="image/png",
                    download_timestamp=f"2026-01-1{i + 1}T00:00:00+00:00",
                )
            )
            repo.set_pipeline_stage(mid, PipelineStage.SCRAPED)
        conn.commit()
        print(f"Seeded {len(specs)} smoketest memes at stage 'scraped'.")
    finally:
        db.close()

    # --- run the real CLI pipeline ------------------------------------------
    proc = subprocess.run(
        [str(PYTHON), str(ROOT / "launcher.py"), "pipeline", "--platform", PLATFORM],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    print(proc.stdout)
    if proc.stderr:
        tail = "\n".join(proc.stderr.splitlines()[-15:])
        print(f"stderr (tail):\n{tail}")

    # --- verify final state ---------------------------------------------------
    db = Database()
    failures: list[str] = []
    try:
        conn = db.connection
        rows = {
            str(r["meme_id"]): r
            for r in conn.execute(
                """
                SELECT m.*, ps.stage FROM memes m
                JOIN meme_pipeline_state ps ON ps.meme_id = m.meme_id
                WHERE m.source_platform = ?
                """,
                (PLATFORM,),
            )
        }
        for mid in MEME_IDS:
            row = rows.get(mid)
            if row is None:
                failures.append(f"{mid}: missing from DB")
                continue
            if row["stage"] != "embedding_ready":
                failures.append(
                    f"{mid}: stage={row['stage']} (expected embedding_ready)"
                )
        for mid in MEME_IDS:
            if mid in rows:
                print(f"  {mid}: status={rows[mid]['duplicate_status']}")
        if "smoke-b" in rows:
            got = str(rows["smoke-b"]["duplicate_status"])
            if got not in ("exact_duplicate", "variant"):
                failures.append(
                    f"smoke-b: duplicate_status={got} "
                    "(expected exact_duplicate/variant for identical twin)"
                )
    finally:
        db.close()

    # --- cleanup ----------------------------------------------------------------
    db = Database()
    try:
        _delete_smoke_rows(db.connection)
    finally:
        db.close()
    print("Cleaned up smoketest rows.")

    if failures:
        print("SMOKE TEST FAILED:")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print(
        "SMOKE TEST PASSED — full pipeline (sanitize -> ocr -> embed -> dedupe) "
        "works end to end."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
