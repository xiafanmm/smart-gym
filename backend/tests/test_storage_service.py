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
    )

    job = storage_service.get_job("video-1")

    assert db_path.exists()
    assert job["status"] == "completed"
    assert job["progress"] == 100
    assert job["score"] == 88
    assert job["detected_action"] == "深蹲"
    assert job["issues"][0]["issue"] == "下蹲深度不足"
    assert job["metrics"][0]["label"] == "髋部深度"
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
        original_filename="pushup.mp4",
        stored_filename="video-3.mp4",
        action_type="俯卧撑",
        video_url="/static/uploads/video-3.mp4",
    )
    storage_service.complete_job(
        video_id="video-3",
        poses=[make_pose()],
        score=91,
        issues=[],
        metrics=[],
        initial_assessment="动作稳定。",
        detected_action="俯卧撑",
    )

    jobs = storage_service.list_jobs(limit=10)

    assert len(jobs) == 1
    assert jobs[0]["video_id"] == "video-3"
    assert jobs[0]["poses"] == []
