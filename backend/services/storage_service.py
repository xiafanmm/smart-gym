import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


BACKEND_DIR = Path(__file__).resolve().parents[1]
DB_PATH = Path(os.getenv("SMART_GYM_DB_PATH", BACKEND_DIR / "data" / "smart_gym.sqlite3"))


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_jobs (
                video_id TEXT PRIMARY KEY,
                original_filename TEXT NOT NULL DEFAULT '',
                stored_filename TEXT NOT NULL,
                action_type TEXT NOT NULL,
                status TEXT NOT NULL,
                progress INTEGER NOT NULL DEFAULT 0,
                video_url TEXT NOT NULL DEFAULT '',
                poses_json TEXT NOT NULL DEFAULT '[]',
                score INTEGER NOT NULL DEFAULT 0,
                issues_json TEXT NOT NULL DEFAULT '[]',
                metrics_json TEXT NOT NULL DEFAULT '[]',
                initial_assessment TEXT NOT NULL DEFAULT '',
                detected_action TEXT NOT NULL DEFAULT '',
                error_message TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT
            )
            """
        )


def create_job(
    *,
    video_id: str,
    original_filename: str,
    stored_filename: str,
    action_type: str,
    video_url: str,
) -> None:
    timestamp = _now_iso()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO analysis_jobs (
                video_id,
                original_filename,
                stored_filename,
                action_type,
                status,
                progress,
                video_url,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, 'processing', 0, ?, ?, ?)
            """,
            (
                video_id,
                original_filename,
                stored_filename,
                action_type,
                video_url,
                timestamp,
                timestamp,
            ),
        )


def update_job_progress(video_id: str, progress: int) -> None:
    progress = max(0, min(100, int(progress)))
    with _connect() as conn:
        conn.execute(
            """
            UPDATE analysis_jobs
            SET progress = ?, updated_at = ?
            WHERE video_id = ? AND status = 'processing'
            """,
            (progress, _now_iso(), video_id),
        )


def complete_job(
    *,
    video_id: str,
    poses: Iterable[Any],
    score: int,
    issues: list[dict[str, Any]],
    metrics: list[dict[str, Any]],
    initial_assessment: str,
    detected_action: str,
) -> None:
    poses_payload = [
        pose.model_dump() if hasattr(pose, "model_dump") else pose
        for pose in poses
    ]
    timestamp = _now_iso()

    with _connect() as conn:
        conn.execute(
            """
            UPDATE analysis_jobs
            SET status = 'completed',
                progress = 100,
                poses_json = ?,
                score = ?,
                issues_json = ?,
                metrics_json = ?,
                initial_assessment = ?,
                detected_action = ?,
                error_message = '',
                updated_at = ?,
                completed_at = ?
            WHERE video_id = ?
            """,
            (
                json.dumps(poses_payload, ensure_ascii=False),
                int(score),
                json.dumps(issues, ensure_ascii=False),
                json.dumps(metrics, ensure_ascii=False),
                initial_assessment,
                detected_action,
                timestamp,
                timestamp,
                video_id,
            ),
        )


def fail_job(video_id: str, error_message: str) -> None:
    with _connect() as conn:
        conn.execute(
            """
            UPDATE analysis_jobs
            SET status = 'failed',
                error_message = ?,
                updated_at = ?
            WHERE video_id = ?
            """,
            (error_message, _now_iso(), video_id),
        )


def get_job(video_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM analysis_jobs WHERE video_id = ?",
            (video_id,),
        ).fetchone()

    if row is None:
        return None

    return _row_to_job(row, include_poses=True)


def list_jobs(limit: int = 50) -> list[dict[str, Any]]:
    limit = max(1, min(200, int(limit)))
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM analysis_jobs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [_row_to_job(row, include_poses=False) for row in rows]


def _loads_json(value: str, fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return fallback


def _row_to_job(row: sqlite3.Row, *, include_poses: bool) -> dict[str, Any]:
    job = dict(row)
    job["issues"] = _loads_json(job.pop("issues_json", "[]"), [])
    job["metrics"] = _loads_json(job.pop("metrics_json", "[]"), [])
    poses_json = job.pop("poses_json", "[]")
    job["poses"] = _loads_json(poses_json, []) if include_poses else []
    return job
