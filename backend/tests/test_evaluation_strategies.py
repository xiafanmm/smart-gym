from models import FramePose, Point
from services.evaluation_strategies import SquatStrategy, evaluate_action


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
