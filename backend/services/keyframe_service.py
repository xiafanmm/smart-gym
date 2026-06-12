from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

import cv2


STATIC_UPLOAD_PREFIX = "/static/uploads"
DEFAULT_MAX_KEYFRAMES = 5
MIN_TIME_GAP_SECONDS = 0.25


def _to_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number < 0:
        return None
    return number


def _pose_timestamp(pose: Any) -> float | None:
    if isinstance(pose, dict):
        return _to_float(pose.get("timestamp"))
    return _to_float(getattr(pose, "timestamp", None))


def _dedupe_times(times: Iterable[float], *, min_gap: float = MIN_TIME_GAP_SECONDS) -> list[float]:
    selected: list[float] = []
    for time_value in times:
        if all(abs(time_value - existing) >= min_gap for existing in selected):
            selected.append(time_value)
    return selected


def build_keyframe_plan(
    issues: list[dict[str, Any]] | None,
    poses: Iterable[Any] | None = None,
    *,
    duration: float | None = None,
    max_keyframes: int = DEFAULT_MAX_KEYFRAMES,
) -> list[dict[str, Any]]:
    """Return normalized keyframe metadata before pixels are extracted."""
    max_keyframes = max(1, min(DEFAULT_MAX_KEYFRAMES, int(max_keyframes)))
    issue_items = issues or []
    plan: list[dict[str, Any]] = []

    for issue in issue_items:
        time_value = _to_float(issue.get("time"))
        if time_value is None:
            continue
        if any(abs(time_value - item["time"]) < MIN_TIME_GAP_SECONDS for item in plan):
            continue
        index = len(plan)
        plan.append(
            {
                "id": f"issue_{index}",
                "time": time_value,
                "issue": issue.get("issue", ""),
                "severity": issue.get("severity", "medium"),
            }
        )
        if len(plan) >= max_keyframes:
            return plan

    if plan:
        return plan

    representative_times = _representative_times(poses, duration=duration)
    for time_value in representative_times[: min(3, max_keyframes)]:
        index = len(plan)
        plan.append(
            {
                "id": f"issue_{index}",
                "time": time_value,
                "issue": "代表性动作画面",
                "severity": "info",
            }
        )
    return plan


def _representative_times(
    poses: Iterable[Any] | None,
    *,
    duration: float | None,
) -> list[float]:
    if duration and duration > 0:
        end_time = max(duration - 0.1, 0)
        return _dedupe_times([0.0, duration / 2, end_time])

    pose_times = [
        timestamp
        for timestamp in (_pose_timestamp(pose) for pose in (poses or []))
        if timestamp is not None
    ]
    if not pose_times:
        return []

    pose_times = sorted(pose_times)
    middle_index = len(pose_times) // 2
    return _dedupe_times([pose_times[0], pose_times[middle_index], pose_times[-1]])


def extract_keyframes(
    *,
    video_id: str,
    video_path: str | Path,
    issues: list[dict[str, Any]] | None,
    poses: Iterable[Any] | None = None,
    upload_dir: str | Path = "uploads",
    max_keyframes: int = DEFAULT_MAX_KEYFRAMES,
) -> list[dict[str, Any]]:
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        print(f"Keyframe extraction skipped: could not open video {video_path}")
        return []

    try:
        fps = capture.get(cv2.CAP_PROP_FPS) or 0
        frame_count = capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        duration = frame_count / fps if fps > 0 and frame_count > 0 else None
        plan = build_keyframe_plan(
            issues,
            poses,
            duration=duration,
            max_keyframes=max_keyframes,
        )
        if not plan:
            return []

        keyframe_dir = Path(upload_dir) / "keyframes" / video_id
        keyframe_dir.mkdir(parents=True, exist_ok=True)

        evidence: list[dict[str, Any]] = []
        for item in plan:
            frame = _read_frame_at(capture, item["time"], fps=fps, duration=duration)
            if frame is None:
                continue

            filename = f"{item['id']}.jpg"
            output_path = keyframe_dir / filename
            if not cv2.imwrite(str(output_path), frame):
                continue

            evidence.append(
                {
                    "id": item["id"],
                    "time": round(float(item["time"]), 2),
                    "image_url": f"{STATIC_UPLOAD_PREFIX}/keyframes/{video_id}/{filename}",
                    "issue": item.get("issue", ""),
                    "severity": item.get("severity", "medium"),
                }
            )

        return evidence
    except Exception as exc:
        print(f"Keyframe extraction failed for {video_id}: {exc}")
        return []
    finally:
        capture.release()


def _read_frame_at(
    capture: cv2.VideoCapture,
    time_value: float,
    *,
    fps: float,
    duration: float | None,
) -> Any | None:
    if duration is not None:
        time_value = max(0.0, min(float(time_value), duration))

    capture.set(cv2.CAP_PROP_POS_MSEC, time_value * 1000)
    ok, frame = capture.read()
    if ok:
        return frame

    if fps <= 0:
        return None

    capture.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(time_value * fps)))
    ok, frame = capture.read()
    return frame if ok else None
