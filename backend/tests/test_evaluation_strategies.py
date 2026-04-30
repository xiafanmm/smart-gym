import pytest

from models import FramePose, Point
from services.evaluation_strategies import (
    DeadliftStrategy,
    PushUpStrategy,
    SquatStrategy,
    evaluate_action,
)


def point(x: float, y: float, visibility: float = 0.95) -> Point:
    return Point(x=x, y=y, z=0.0, visibility=visibility)


def squat_frame(
    *,
    timestamp: float,
    hip_y: float,
    knee_y: float = 0.65,
    ankle_x: float = 0.85,
    ankle_y: float = 0.85,
) -> FramePose:
    return FramePose(
        timestamp=timestamp,
        keypoints={
            "left_hip": point(0.5, hip_y),
            "right_hip": point(0.62, hip_y),
            "left_knee": point(0.5, knee_y),
            "left_ankle": point(ankle_x, ankle_y),
        },
    )


def make_squat_sequence(hip_y: float) -> list[FramePose]:
    return [
        squat_frame(timestamp=i / 30.0, hip_y=hip_y)
        for i in range(12)
    ]


def deadlift_frame(
    *,
    timestamp: float,
    shoulder_y: float,
    hip_y: float = 0.55,
    knee_y: float = 0.70,
    wrist_y: float = 0.20,
) -> FramePose:
    return FramePose(
        timestamp=timestamp,
        keypoints={
            "left_shoulder": point(0.45, shoulder_y),
            "left_hip": point(0.50, hip_y),
            "left_knee": point(0.50, knee_y),
            "left_ankle": point(0.50, 0.90),
            "left_wrist": point(0.42, wrist_y),
        },
    )


def make_deadlift_sequence(mid_shoulder_y: float) -> list[FramePose]:
    frames = [
        deadlift_frame(timestamp=i / 30.0, shoulder_y=0.40, wrist_y=0.20)
        for i in range(12)
    ]
    frames[0] = deadlift_frame(timestamp=0.0, shoulder_y=0.25, wrist_y=0.20)
    frames[5] = deadlift_frame(
        timestamp=5 / 30.0,
        shoulder_y=mid_shoulder_y,
        wrist_y=0.70,
    )
    return frames


def pushup_frame(
    *,
    timestamp: float,
    hip_y: float,
) -> FramePose:
    return FramePose(
        timestamp=timestamp,
        keypoints={
            "left_shoulder": point(0.40, 0.65),
            "left_elbow": point(0.50, 0.75),
            "left_wrist": point(0.60, 0.65),
            "left_hip": point(0.60, hip_y),
            "left_ankle": point(0.80, 0.75),
        },
    )


def make_pushup_sequence(hip_y: float) -> list[FramePose]:
    return [
        pushup_frame(timestamp=i / 30.0, hip_y=hip_y)
        for i in range(12)
    ]


def test_squat_strategy_passes_when_hip_is_below_knee():
    score, issues, metrics = SquatStrategy().evaluate(make_squat_sequence(hip_y=0.8))

    depth_metric = next(m for m in metrics if m["label"] == "髋部深度")

    assert score == 100
    assert issues == []
    assert depth_metric["status"] == "达标"


def test_squat_strategy_flags_insufficient_depth():
    score, issues, metrics = SquatStrategy().evaluate(make_squat_sequence(hip_y=0.5))

    depth_metric = next(m for m in metrics if m["label"] == "髋部深度")

    assert score == 85
    assert any("下蹲深度不够" in issue["issue"] for issue in issues)
    assert depth_metric["status"] == "不足"


def test_evaluate_action_uses_selected_action_type_and_adds_summary_metrics():
    score, issues, metrics, detected_action = evaluate_action(
        make_squat_sequence(hip_y=0.8),
        action_type="深蹲",
    )

    metric_labels = {m["label"] for m in metrics}

    assert score == 100
    assert issues == []
    assert detected_action == "深蹲"
    assert "视频时长" in metric_labels
    assert "估算动作次数" in metric_labels


def test_evaluate_action_rejects_removed_action_type():
    with pytest.raises(ValueError):
        evaluate_action(make_squat_sequence(hip_y=0.8), action_type="划船")


def test_deadlift_strategy_passes_when_shoulder_stays_above_hip_and_lockout_is_straight():
    score, issues, metrics = DeadliftStrategy().evaluate(
        make_deadlift_sequence(mid_shoulder_y=0.45)
    )

    shoulder_metric = next(m for m in metrics if m["label"] == "拉起中段肩髋位置")
    lockout_metric = next(m for m in metrics if m["label"] == "顶部锁定腿部角度")

    assert score == 100
    assert issues == []
    assert shoulder_metric["status"] == "正常"
    assert lockout_metric["status"] == "正常"


def test_deadlift_strategy_flags_hip_rising_too_early():
    score, issues, metrics = DeadliftStrategy().evaluate(
        make_deadlift_sequence(mid_shoulder_y=0.75)
    )

    shoulder_metric = next(m for m in metrics if m["label"] == "拉起中段肩髋位置")

    assert score == 75
    assert shoulder_metric["status"] == "偏差"
    assert any("髋部抬起过快" in issue["issue"] for issue in issues)


def test_pushup_strategy_passes_when_elbow_depth_and_body_line_are_valid():
    score, issues, metrics = PushUpStrategy().evaluate(make_pushup_sequence(hip_y=0.70))

    elbow_metric = next(m for m in metrics if m["label"] == "最低点肘部角度")
    body_metric = next(m for m in metrics if m["label"] == "身体直线度")

    assert score == 100
    assert issues == []
    assert elbow_metric["status"] == "正常"
    assert body_metric["status"] == "正常"


def test_pushup_strategy_flags_body_not_in_straight_line():
    score, issues, metrics = PushUpStrategy().evaluate(make_pushup_sequence(hip_y=0.90))

    body_metric = next(m for m in metrics if m["label"] == "身体直线度")

    assert score == 85
    assert body_metric["status"] == "偏差"
    assert any("身体不成直线" in issue["issue"] for issue in issues)
