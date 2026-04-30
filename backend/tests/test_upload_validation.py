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


def test_save_upload_file_rejects_large_file_and_removes_partial_file(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 5)
    file_path = tmp_path / "too-large.mp4"

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(main.save_upload_file(FakeUpload([b"1234", b"56"]), str(file_path)))

    assert exc_info.value.status_code == 413
    assert not file_path.exists()
