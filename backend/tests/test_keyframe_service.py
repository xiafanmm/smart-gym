from services.keyframe_service import build_keyframe_plan


def test_build_keyframe_plan_prioritizes_issue_times_dedupes_and_limits():
    issues = [
        {"time": 1.0, "issue": "膝盖内扣", "severity": "high"},
        {"time": 1.1, "issue": "重复时间附近的问题", "severity": "medium"},
        {"time": 2.5, "issue": "下蹲深度不足", "severity": "medium"},
        {"time": 3.5, "issue": "核心松散", "severity": "low"},
        {"time": 4.5, "issue": "节奏过快", "severity": "low"},
    ]

    plan = build_keyframe_plan(issues, max_keyframes=3)

    assert [item["id"] for item in plan] == ["issue_0", "issue_1", "issue_2"]
    assert [item["time"] for item in plan] == [1.0, 2.5, 3.5]
    assert plan[0]["issue"] == "膝盖内扣"
    assert plan[0]["severity"] == "high"


def test_build_keyframe_plan_falls_back_to_representative_times():
    plan = build_keyframe_plan([], duration=9.0)

    assert [item["id"] for item in plan] == ["issue_0", "issue_1", "issue_2"]
    assert [item["time"] for item in plan] == [0.0, 4.5, 8.9]
    assert all(item["issue"] == "代表性动作画面" for item in plan)
