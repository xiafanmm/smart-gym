import pytest

from models import FramePose, Point
from services.evaluation_strategies import (
    BenchPressStrategy,
    BicepCurlStrategy,
    DeadliftStrategy,
    PullUpStrategy,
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


def make_deadlift_early_hip_rise_sequence() -> list[FramePose]:
    frames = [
        deadlift_frame(timestamp=i / 30.0, shoulder_y=0.58, hip_y=0.68, wrist_y=0.84)
        for i in range(12)
    ]
    frames[5] = deadlift_frame(
        timestamp=5 / 30.0,
        shoulder_y=0.58,
        hip_y=0.56,
        wrist_y=0.84,
    )
    frames[8] = deadlift_frame(
        timestamp=8 / 30.0,
        shoulder_y=0.45,
        hip_y=0.55,
        wrist_y=0.70,
    )
    frames[11] = deadlift_frame(
        timestamp=11 / 30.0,
        shoulder_y=0.25,
        hip_y=0.50,
        wrist_y=0.40,
    )
    return frames


def bench_frame(
    *,
    timestamp: float,
    right_wrist_y: float = 0.60,
) -> FramePose:
    return FramePose(
        timestamp=timestamp,
        keypoints={
            "left_shoulder": point(0.40, 0.60),
            "left_elbow": point(0.50, 0.70),
            "left_wrist": point(0.60, 0.60),
            "right_shoulder": point(0.70, 0.60),
            "right_elbow": point(0.80, 0.70),
            "right_wrist": point(0.90, right_wrist_y),
        },
    )


def make_bench_sequence(right_wrist_y: float = 0.60) -> list[FramePose]:
    return [
        bench_frame(timestamp=i / 30.0, right_wrist_y=right_wrist_y)
        for i in range(12)
    ]


def pullup_frame(
    *,
    timestamp: float,
    phase: str,
) -> FramePose:
    if phase == "top":
        return FramePose(
            timestamp=timestamp,
            keypoints={
                "left_shoulder": point(0.50, 0.10),
                "left_elbow": point(0.50, 0.25),
                "left_wrist": point(0.55, 0.20),
            },
        )
    if phase == "shallow_top":
        return FramePose(
            timestamp=timestamp,
            keypoints={
                "left_shoulder": point(0.50, 0.10),
                "left_elbow": point(0.50, 0.20),
                "left_wrist": point(0.50, 0.30),
            },
        )
    return FramePose(
        timestamp=timestamp,
        keypoints={
            "left_shoulder": point(0.50, 0.30),
            "left_elbow": point(0.50, 0.60),
            "left_wrist": point(0.50, 0.90),
        },
    )


def make_pullup_sequence(top_phase: str = "top") -> list[FramePose]:
    frames = [pullup_frame(timestamp=i / 30.0, phase="bottom") for i in range(12)]
    frames[3] = pullup_frame(timestamp=3 / 30.0, phase=top_phase)
    return frames


def pullup_bar_grip_frame(
    *,
    timestamp: float,
    phase: str,
    top_gap: float = 0.01,
    noisy_left_bottom: bool = False,
) -> FramePose:
    if phase == "top":
        wrist_y = 0.34
        shoulder_y = wrist_y + top_gap
        return FramePose(
            timestamp=timestamp,
            keypoints={
                "left_shoulder": point(0.42, shoulder_y),
                "left_elbow": point(0.36, shoulder_y + 0.06),
                "left_wrist": point(0.42, wrist_y),
                "right_shoulder": point(0.58, shoulder_y),
                "right_elbow": point(0.64, shoulder_y + 0.06),
                "right_wrist": point(0.58, wrist_y),
            },
        )

    left_visibility = 0.4 if noisy_left_bottom else 0.95
    left_elbow_y = 0.56 if noisy_left_bottom else 0.45
    return FramePose(
        timestamp=timestamp,
        keypoints={
            "left_shoulder": point(0.42, 0.55),
            "left_elbow": point(0.36, left_elbow_y, visibility=left_visibility),
            "left_wrist": point(0.43, 0.34, visibility=left_visibility),
            "right_shoulder": point(0.58, 0.55),
            "right_elbow": point(0.58, 0.45),
            "right_wrist": point(0.58, 0.34),
        },
    )


def make_pullup_bar_grip_sequence(*, top_gap: float = 0.01) -> list[FramePose]:
    frames = [
        pullup_bar_grip_frame(
            timestamp=i / 30.0,
            phase="bottom",
            noisy_left_bottom=True,
        )
        for i in range(12)
    ]
    frames[5] = pullup_bar_grip_frame(
        timestamp=5 / 30.0,
        phase="top",
        top_gap=top_gap,
    )
    return frames


def bicep_frame(
    *,
    timestamp: float,
    phase: str,
    shoulder_x: float = 0.50,
) -> FramePose:
    if phase == "top":
        return FramePose(
            timestamp=timestamp,
            keypoints={
                "left_shoulder": point(shoulder_x, 0.10),
                "left_elbow": point(0.50, 0.25),
                "left_wrist": point(0.55, 0.20),
            },
        )
    return FramePose(
        timestamp=timestamp,
        keypoints={
            "left_shoulder": point(shoulder_x, 0.20),
            "left_elbow": point(0.50, 0.55),
            "left_wrist": point(0.50, 0.90),
        },
    )


def make_bicep_sequence(*, unstable_shoulders: bool = False) -> list[FramePose]:
    frames = [
        bicep_frame(
            timestamp=i / 30.0,
            phase="bottom",
            shoulder_x=0.60 if i % 2 == 0 else 0.40,
        )
        for i in range(12)
    ]
    frames[2] = bicep_frame(timestamp=2 / 30.0, phase="top")
    frames[10] = bicep_frame(timestamp=10 / 30.0, phase="bottom")

    if not unstable_shoulders:
        frames = [
            bicep_frame(
                timestamp=frame.timestamp,
                phase="top" if idx == 2 else "bottom",
            )
            for idx, frame in enumerate(frames)
        ]

    return frames


def make_bicep_lean_sequence(*, hip_x: float = 0.0) -> list[FramePose]:
    frames = make_bicep_sequence()
    leaned_frames = []
    for frame in frames:
        kpts = dict(frame.keypoints)
        kpts["left_hip"] = point(hip_x, 0.75)
        leaned_frames.append(FramePose(timestamp=frame.timestamp, keypoints=kpts))
    return leaned_frames


def bicep_angle_frame(
    *,
    timestamp: float,
    elbow_angle: float,
    forearm_length: float,
    shoulder_x: float = 0.50,
) -> FramePose:
    import math

    elbow_x = 0.50
    elbow_y = 0.50
    wrist_x = elbow_x + math.sin(math.radians(elbow_angle)) * forearm_length
    wrist_y = elbow_y - math.cos(math.radians(elbow_angle)) * forearm_length
    return FramePose(
        timestamp=timestamp,
        keypoints={
            "left_shoulder": point(shoulder_x, 0.30),
            "left_elbow": point(elbow_x, elbow_y),
            "left_wrist": point(wrist_x, wrist_y),
        },
    )


def make_bicep_projection_sequence() -> list[FramePose]:
    frames = [
        bicep_angle_frame(
            timestamp=i / 30.0,
            elbow_angle=135,
            forearm_length=0.20,
            shoulder_x=0.50,
        )
        for i in range(12)
    ]
    frames[3] = bicep_angle_frame(
        timestamp=3 / 30.0,
        elbow_angle=80,
        forearm_length=0.65,
    )
    frames[5] = bicep_angle_frame(
        timestamp=5 / 30.0,
        elbow_angle=65,
        forearm_length=0.20,
    )
    frames[8] = bicep_angle_frame(
        timestamp=8 / 30.0,
        elbow_angle=120,
        forearm_length=0.80,
    )
    frames[10] = bicep_angle_frame(
        timestamp=10 / 30.0,
        elbow_angle=140,
        forearm_length=0.20,
    )
    return frames


def test_squat_strategy_passes_when_hip_is_below_knee():
    score, issues, metrics = SquatStrategy().evaluate(make_squat_sequence(hip_y=0.8))

    depth_metric = next(m for m in metrics if m["label"] == "髋部深度")

    assert score == 100
    assert issues == []
    assert depth_metric["status"] == "达标"


def test_squat_strategy_allows_small_depth_projection_tolerance():
    score, issues, metrics = SquatStrategy().evaluate(make_squat_sequence(hip_y=0.625))

    depth_metric = next(m for m in metrics if m["label"] == "髋部深度")

    assert score == 100
    assert issues == []
    assert depth_metric["status"] == "达标"
    assert depth_metric["value"] == "接近膝盖"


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


def test_deadlift_strategy_flags_early_hip_rise_before_bar_moves():
    score, issues, metrics = DeadliftStrategy().evaluate(
        make_deadlift_early_hip_rise_sequence()
    )

    early_metric = next(m for m in metrics if m["label"] == "起拉早期髋肩同步")

    assert score == 75
    assert early_metric["status"] == "偏差"
    assert any("起拉早期髋部抬起过快" in issue["issue"] for issue in issues)


def test_bench_press_strategy_passes_when_depth_and_symmetry_are_valid():
    score, issues, metrics = BenchPressStrategy().evaluate(make_bench_sequence())

    elbow_metric = next(m for m in metrics if m["label"] == "最低点肘部角度")
    symmetry_metric = next(m for m in metrics if m["label"] == "双侧肘角差")

    assert score == 100
    assert issues == []
    assert elbow_metric["status"] == "正常"
    assert symmetry_metric["status"] == "正常"


def test_bench_press_strategy_flags_asymmetric_elbow_angles():
    score, issues, metrics = BenchPressStrategy().evaluate(make_bench_sequence(right_wrist_y=0.70))

    symmetry_metric = next(m for m in metrics if m["label"] == "双侧肘角差")

    assert score == 90
    assert symmetry_metric["status"] == "偏差"
    assert any("两侧发力不均" in issue["issue"] for issue in issues)


def test_bench_press_strategy_ignores_low_confidence_wrist_outlier():
    frames = make_bench_sequence()
    noisy_keypoints = dict(frames[6].keypoints)
    noisy_keypoints["left_wrist"] = point(0.60, 1.50, visibility=0.2)
    frames[6] = FramePose(timestamp=frames[6].timestamp, keypoints=noisy_keypoints)

    score, issues, metrics = BenchPressStrategy().evaluate(frames)

    elbow_metric = next(m for m in metrics if m["label"] == "最低点肘部角度")

    assert score == 100
    assert issues == []
    assert elbow_metric["status"] == "正常"


def test_pullup_strategy_passes_when_top_and_bottom_range_are_valid():
    score, issues, metrics = PullUpStrategy().evaluate(make_pullup_sequence())

    top_metric = next(m for m in metrics if m["label"] == "顶部肘角")
    bottom_metric = next(m for m in metrics if m["label"] == "底部伸展角")

    assert score == 100
    assert issues == []
    assert top_metric["status"] == "正常"
    assert bottom_metric["status"] == "正常"


def test_pullup_strategy_flags_incomplete_top_position():
    score, issues, metrics = PullUpStrategy().evaluate(make_pullup_sequence(top_phase="shallow_top"))

    top_metric = next(m for m in metrics if m["label"] == "顶部肘角")

    assert score == 80
    assert top_metric["status"] == "偏差"
    assert any("未拉到位" in issue["issue"] for issue in issues)


def test_pullup_strategy_uses_shoulder_height_and_visible_arm_for_bar_grip():
    score, issues, metrics = PullUpStrategy().evaluate(make_pullup_bar_grip_sequence())

    top_height_metric = next(m for m in metrics if m["label"] == "顶部肩腕高度差")
    bottom_metric = next(m for m in metrics if m["label"] == "底部伸展角")

    assert score == 100
    assert issues == []
    assert top_height_metric["status"] == "正常"
    assert bottom_metric["status"] == "正常"


def test_pullup_strategy_flags_incomplete_top_height_even_with_bent_elbows():
    score, issues, metrics = PullUpStrategy().evaluate(make_pullup_bar_grip_sequence(top_gap=0.05))

    top_height_metric = next(m for m in metrics if m["label"] == "顶部肩腕高度差")
    top_elbow_metric = next(m for m in metrics if m["label"] == "顶部肘角")

    assert score == 80
    assert top_height_metric["status"] == "偏差"
    assert top_elbow_metric["status"] == "正常"
    assert any("未拉到位" in issue["issue"] for issue in issues)


def test_bicep_curl_strategy_passes_when_range_and_stability_are_valid():
    score, issues, metrics = BicepCurlStrategy().evaluate(make_bicep_sequence())

    top_metric = next(m for m in metrics if m["label"] == "顶部弯举角度")
    bottom_metric = next(m for m in metrics if m["label"] == "底部伸展角度")
    stability_metric = next(m for m in metrics if m["label"] == "肩膀稳定性（X轴标准差）")

    assert score == 100
    assert issues == []
    assert top_metric["status"] == "正常"
    assert bottom_metric["status"] == "正常"
    assert stability_metric["status"] == "正常"


def test_bicep_curl_strategy_flags_shoulder_swing():
    score, issues, metrics = BicepCurlStrategy().evaluate(make_bicep_sequence(unstable_shoulders=True))

    stability_metric = next(m for m in metrics if m["label"] == "肩膀稳定性（X轴标准差）")

    assert score == 85
    assert stability_metric["status"] == "偏差"
    assert any("身体借力过多" in issue["issue"] for issue in issues)


def test_bicep_curl_strategy_flags_static_torso_lean():
    score, issues, metrics = BicepCurlStrategy().evaluate(make_bicep_lean_sequence())

    torso_metric = next(m for m in metrics if m["label"] == "躯干倾斜角度（P90）")

    assert score == 80
    assert torso_metric["status"] == "偏差"
    assert torso_metric["value"] >= 40
    assert any("躯干前倾" in issue["issue"] for issue in issues)


def test_bicep_curl_strategy_allows_mild_static_torso_angle():
    score, issues, metrics = BicepCurlStrategy().evaluate(make_bicep_lean_sequence(hip_x=0.28))

    torso_metric = next(m for m in metrics if m["label"] == "躯干倾斜角度（P90）")

    assert score == 100
    assert issues == []
    assert torso_metric["status"] == "正常"
    assert 20 <= torso_metric["value"] <= 25


def test_bicep_curl_strategy_uses_angle_extremes_instead_of_wrist_height():
    score, issues, metrics = BicepCurlStrategy().evaluate(make_bicep_projection_sequence())

    top_metric = next(m for m in metrics if m["label"] == "顶部弯举角度")
    bottom_metric = next(m for m in metrics if m["label"] == "底部伸展角度")

    assert score == 100
    assert issues == []
    assert top_metric["status"] == "正常"
    assert 64 <= top_metric["value"] <= 65
    assert bottom_metric["status"] == "正常"
    assert bottom_metric["value"] == 140
