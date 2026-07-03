import sqlite3

from models import FramePose, Point
from services import storage_service


def configure_temp_db(monkeypatch, tmp_path):
    db_path = tmp_path / "smart_gym_test.sqlite3"
    monkeypatch.setattr(storage_service, "DB_PATH", db_path)
    storage_service.init_db()
    return db_path


def make_pose() -> FramePose:
    return FramePose(
        timestamp=1.25,
        keypoints={
            "left_hip": Point(x=0.4, y=0.6, z=0.0, visibility=0.9),
            "left_knee": Point(x=0.4, y=0.7, z=0.0, visibility=0.9),
        },
    )


def test_create_update_and_complete_job_round_trip(monkeypatch, tmp_path):
    db_path = configure_temp_db(monkeypatch, tmp_path)

    storage_service.create_job(
        video_id="video-1",
        original_filename="squat.mp4",
        stored_filename="video-1.mp4",
        action_type="深蹲",
        video_url="/static/uploads/video-1.mp4",
        user_id="client-a",
    )
    storage_service.update_job_progress("video-1", 42)
    storage_service.complete_job(
        video_id="video-1",
        poses=[make_pose()],
        score=88,
        issues=[{"time": 1.2, "issue": "下蹲深度不足", "severity": "medium"}],
        metrics=[{"label": "髋部深度", "value": "高于膝盖", "status": "不足"}],
        initial_assessment="整体不错，但还可以更深。",
        detected_action="深蹲",
        visual_evidence=[
            {
                "id": "issue_0",
                "time": 1.2,
                "image_url": "/static/uploads/keyframes/video-1/issue_0.jpg",
                "issue": "下蹲深度不足",
                "severity": "medium",
            }
        ],
        visual_assessment="画面显示最低点控制还可以，指标提示深度不足。",
    )

    job = storage_service.get_job("video-1")

    assert db_path.exists()
    assert job["status"] == "completed"
    assert job["user_id"] == "client-a"
    assert job["progress"] == 100
    assert job["score"] == 88
    assert job["detected_action"] == "深蹲"
    assert job["issues"][0]["issue"] == "下蹲深度不足"
    assert job["metrics"][0]["label"] == "髋部深度"
    assert job["visual_evidence"][0]["id"] == "issue_0"
    assert job["visual_assessment"] == "画面显示最低点控制还可以，指标提示深度不足。"
    assert job["poses"][0]["timestamp"] == 1.25


def test_fail_job_persists_error_message(monkeypatch, tmp_path):
    configure_temp_db(monkeypatch, tmp_path)

    storage_service.create_job(
        video_id="video-2",
        original_filename="deadlift.mp4",
        stored_filename="video-2.mp4",
        action_type="硬拉",
        video_url="/static/uploads/video-2.mp4",
    )
    storage_service.fail_job("video-2", "Could not open video file.")

    job = storage_service.get_job("video-2")

    assert job["status"] == "failed"
    assert job["error_message"] == "Could not open video file."


def test_list_jobs_excludes_heavy_pose_payload(monkeypatch, tmp_path):
    configure_temp_db(monkeypatch, tmp_path)

    storage_service.create_job(
        video_id="video-3",
        original_filename="bench.mp4",
        stored_filename="video-3.mp4",
        action_type="卧推",
        video_url="/static/uploads/video-3.mp4",
    )
    storage_service.complete_job(
        video_id="video-3",
        poses=[make_pose()],
        score=91,
        issues=[],
        metrics=[],
        initial_assessment="动作稳定。",
        detected_action="卧推",
    )

    jobs = storage_service.list_jobs(limit=10)

    assert len(jobs) == 1
    assert jobs[0]["video_id"] == "video-3"
    assert jobs[0]["poses"] == []


def test_list_jobs_filters_by_user_without_legacy_anonymous_rows(monkeypatch, tmp_path):
    configure_temp_db(monkeypatch, tmp_path)

    for video_id, user_id in [
        ("video-client-a", "client-a"),
        ("video-client-b", "client-b"),
        ("video-legacy", None),
    ]:
        storage_service.create_job(
            video_id=video_id,
            original_filename=f"{video_id}.mp4",
            stored_filename=f"{video_id}.mp4",
            action_type="深蹲",
            video_url=f"/static/uploads/{video_id}.mp4",
            user_id=user_id,
        )

    jobs = storage_service.list_jobs(limit=10, user_id="client-a")
    video_ids = {job["video_id"] for job in jobs}

    assert "video-client-a" in video_ids
    assert "video-legacy" not in video_ids
    assert "video-client-b" not in video_ids


def test_delete_job_requires_matching_user(monkeypatch, tmp_path):
    configure_temp_db(monkeypatch, tmp_path)

    for video_id, user_id in [
        ("video-client-a", "client-a"),
        ("video-client-b", "client-b"),
    ]:
        storage_service.create_job(
            video_id=video_id,
            original_filename=f"{video_id}.mp4",
            stored_filename=f"{video_id}.mp4",
            action_type="深蹲",
            video_url=f"/static/uploads/{video_id}.mp4",
            user_id=user_id,
        )

    assert storage_service.delete_job("video-client-b", user_id="client-a") is None

    deleted = storage_service.delete_job("video-client-a", user_id="client-a")
    remaining_ids = {job["video_id"] for job in storage_service.list_jobs(limit=10)}

    assert deleted["stored_filename"] == "video-client-a.mp4"
    assert "video-client-a" not in remaining_ids
    assert "video-client-b" in remaining_ids


def test_delete_jobs_for_user_only_removes_that_users_jobs(monkeypatch, tmp_path):
    configure_temp_db(monkeypatch, tmp_path)

    for video_id, user_id in [
        ("video-client-a-1", "client-a"),
        ("video-client-a-2", "client-a"),
        ("video-client-b", "client-b"),
    ]:
        storage_service.create_job(
            video_id=video_id,
            original_filename=f"{video_id}.mp4",
            stored_filename=f"{video_id}.mp4",
            action_type="深蹲",
            video_url=f"/static/uploads/{video_id}.mp4",
            user_id=user_id,
        )

    deleted = storage_service.delete_jobs_for_user("client-a")
    deleted_ids = {job["video_id"] for job in deleted}
    remaining_ids = {job["video_id"] for job in storage_service.list_jobs(limit=10)}

    assert deleted_ids == {"video-client-a-1", "video-client-a-2"}
    assert remaining_ids == {"video-client-b"}


def test_init_db_migrates_legacy_database_without_user_id(monkeypatch, tmp_path):
    db_path = tmp_path / "legacy.sqlite3"
    monkeypatch.setattr(storage_service, "DB_PATH", db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE analysis_jobs (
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

    storage_service.init_db()

    with storage_service._connect() as conn:
        job_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(analysis_jobs)").fetchall()
        }

    assert "user_id" in job_columns
    assert "visual_evidence_json" in job_columns
    assert "visual_assessment" in job_columns
