import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import main


class FakeUpload:
    def __init__(self, chunks: list[bytes]):
        self._chunks = iter(chunks)

    async def read(self, _size: int) -> bytes:
        return next(self._chunks, b"")


def upload(filename: str, content_type: str):
    return SimpleNamespace(filename=filename, content_type=content_type)


def test_validate_video_upload_accepts_supported_video():
    ext = main.validate_video_upload(upload("squat.MP4", "video/mp4"))

    assert ext == ".mp4"


def test_validate_video_upload_rejects_unsupported_extension():
    with pytest.raises(HTTPException) as exc_info:
        main.validate_video_upload(upload("notes.txt", "text/plain"))

    assert exc_info.value.status_code == 400
    assert "Unsupported video format" in exc_info.value.detail


def test_validate_video_upload_rejects_non_video_content_type():
    with pytest.raises(HTTPException) as exc_info:
        main.validate_video_upload(upload("fake.mp4", "application/pdf"))

    assert exc_info.value.status_code == 400
    assert "not recognized as a video" in exc_info.value.detail


def test_validate_action_type_rejects_removed_actions():
    with pytest.raises(HTTPException) as exc_info:
        main.validate_action_type("划船")

    assert exc_info.value.status_code == 400
    assert "Unsupported action type" in exc_info.value.detail


def test_save_upload_file_rejects_large_file_and_removes_partial_file(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 5)
    file_path = tmp_path / "too-large.mp4"

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(main.save_upload_file(FakeUpload([b"1234", b"56"]), str(file_path)))

    assert exc_info.value.status_code == 413
    assert not file_path.exists()


def test_delete_uploaded_files_only_removes_files_inside_upload_dir(monkeypatch, tmp_path):
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    video_file = upload_dir / "video.mp4"
    outside_file = tmp_path / "outside.mp4"
    video_file.write_bytes(b"video")
    outside_file.write_bytes(b"outside")

    monkeypatch.setattr(main, "UPLOAD_DIR", str(upload_dir))

    deleted_count = main.delete_uploaded_files([
        {"stored_filename": "video.mp4"},
        {"stored_filename": "../outside.mp4"},
    ])

    assert deleted_count == 1
    assert not video_file.exists()
    assert outside_file.exists()


def test_delete_uploaded_files_removes_keyframe_directory(monkeypatch, tmp_path):
    upload_dir = tmp_path / "uploads"
    keyframe_dir = upload_dir / "keyframes" / "video-1"
    keyframe_dir.mkdir(parents=True)
    video_file = upload_dir / "video-1.mp4"
    keyframe_file = keyframe_dir / "issue_0.jpg"
    video_file.write_bytes(b"video")
    keyframe_file.write_bytes(b"image")

    monkeypatch.setattr(main, "UPLOAD_DIR", str(upload_dir))

    deleted_count = main.delete_uploaded_files([
        {"video_id": "video-1", "stored_filename": "video-1.mp4"},
    ])

    assert deleted_count == 2
    assert not video_file.exists()
    assert not keyframe_dir.exists()
