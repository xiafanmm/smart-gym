import math
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Tuple

from models import FramePose, Point, VideoAnalysisResult

# Import the new ActionClassifier
from services.action_classifier import ActionClassifier
from services.geometry_utils import calculate_angle, is_point_visible

# Initialize the classifier globally (or dependency injection)
action_classifier = ActionClassifier()

_BICEP_TORSO_LEAN_OK_DEG = 30
_BICEP_TORSO_LEAN_HIGH_DEG = 40


def _is_point_in_frame(point: Point, margin: float = 0.05) -> bool:
    return (
        -margin <= point.x <= 1.0 + margin
        and -margin <= point.y <= 1.0 + margin
    )


def _is_visible_in_frame(point: Point, threshold: float = 0.6) -> bool:
    return is_point_visible(point, threshold=threshold) and _is_point_in_frame(point)


def _estimate_reps(poses: List[FramePose], action_name: str) -> int:
    """Simple rep counting via mean-crossing on the primary joint Y coordinate."""
    lower_body = {"深蹲", "硬拉"}
    key = "left_hip" if action_name in lower_body else "left_wrist"

    values = [f.keypoints[key].y for f in poses if key in f.keypoints]
    if len(values) < 20:
        return 1

    mean = sum(values) / len(values)
    crossings = 0
    for i in range(1, len(values)):
        prev_above = values[i - 1] >= mean
        curr_above = values[i] >= mean
        if prev_above != curr_above:
            crossings += 1

    return max(1, crossings // 2)


class BaseActionStrategy(ABC):
    """
    所有特定健身动作评估规则的抽象基类（例如：深蹲、硬拉）
    """
    @abstractmethod
    def evaluate(self, poses: List[FramePose]) -> Tuple[int, List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        接收完整的骨架姿势时间序列并返回：
        1. 满分为100分的最终得分
        2. 检测到的问题列表（时间戳、描述、严重程度）
        3. 关键指标列表（label、value、unit、ideal、status）
        """
        pass


class SquatStrategy(BaseActionStrategy):
    def evaluate(self, poses: List[FramePose]) -> Tuple[int, List[Dict[str, Any]], List[Dict[str, Any]]]:
        issues = []
        score = 100
        metrics = []
        depth_tolerance = 0.03

        if len(poses) < 10:
            return 0, [{"time": 0, "issue": "视频太短或未检测到人体骨架。", "severity": "high"}], []

        # 找到深蹲的最深点
        max_hip_y = -1
        deepest_frame_idx = -1

        for idx, frame in enumerate(poses):
            kpts = frame.keypoints
            if "left_hip" in kpts and "right_hip" in kpts:
                if kpts["left_hip"].y > max_hip_y:
                    max_hip_y = kpts["left_hip"].y
                    deepest_frame_idx = idx

        if deepest_frame_idx == -1:
            return 50, [{"time": 0, "issue": "无法清晰捕捉到核心关节（髋/膝盖）。", "severity": "high"}], []

        deep_frame = poses[deepest_frame_idx]
        kpts = deep_frame.keypoints
        time_sec = deep_frame.timestamp

        depth_measurements = []
        for side in ("left", "right"):
            hip_name = f"{side}_hip"
            knee_name = f"{side}_knee"
            if hip_name in kpts and knee_name in kpts:
                hip = kpts[hip_name]
                knee = kpts[knee_name]
                if is_point_visible(hip) and is_point_visible(knee):
                    depth_measurements.append({
                        "side": side,
                        "hip": hip,
                        "knee": knee,
                        "margin": hip.y - knee.y,
                    })

        best_depth = max(depth_measurements, key=lambda item: item["margin"]) if depth_measurements else None
        if best_depth:
            hip_below = best_depth["margin"] >= -depth_tolerance
            if best_depth["margin"] >= 0:
                depth_value = "低于膝盖"
            elif hip_below:
                depth_value = "接近膝盖"
            else:
                depth_value = "高于膝盖"

            metrics.append({
                "label": "髋部深度",
                "value": depth_value,
                "ideal": "低于或接近膝盖",
                "status": "达标" if hip_below else "不足"
            })
            if not hip_below:
                score -= 15
                issues.append({
                    "time": time_sec,
                    "issue": "下蹲深度不够（半蹲）。理想的标准深蹲中，您的髋部折痕应该低于或接近膝盖的最高点。",
                    "severity": "medium"
                })

        if best_depth:
            side = best_depth["side"]
            hip_name = f"{side}_hip"
            knee_name = f"{side}_knee"
            ankle_name = f"{side}_ankle"

            if ankle_name in kpts:
                hip = kpts[hip_name]
                knee = kpts[knee_name]
                ankle = kpts[ankle_name]

                if is_point_visible(hip) and is_point_visible(knee) and is_point_visible(ankle):
                    leg_angle = calculate_angle(hip, knee, ankle, use_z=False)
                    metrics.append({
                        "label": "最低点膝盖角度",
                        "value": int(leg_angle),
                        "unit": "°",
                        "ideal": "≥50°",
                        "status": "正常" if leg_angle >= 50 else "偏差"
                    })
                    if leg_angle < 50:
                        score -= 10
                        issues.append({
                            "time": time_sec,
                            "issue": f"膝盖夹角过小 ({int(leg_angle)}°)，重心或有前倾风险。请保持膝盖与脚尖方向一致，不要过度内扣。",
                            "severity": "medium"
                        })

        if score < 0:
            score = 0
        return score, issues, metrics


class DeadliftStrategy(BaseActionStrategy):
    def evaluate(self, poses: List[FramePose]) -> Tuple[int, List[Dict[str, Any]], List[Dict[str, Any]]]:
        issues = []
        score = 100
        metrics = []

        if len(poses) < 10:
            return 0, [{"time": 0, "issue": "视频太短或未检测到人体骨架。", "severity": "high"}], []

        pull_samples = []
        for idx, frame in enumerate(poses):
            kpts = frame.keypoints
            names = ["left_shoulder", "left_hip", "left_knee", "left_wrist"]
            if all(name in kpts and is_point_visible(kpts[name], threshold=0.5) for name in names):
                pull_samples.append({
                    "idx": idx,
                    "frame": frame,
                    "shoulder": kpts["left_shoulder"],
                    "hip": kpts["left_hip"],
                    "knee": kpts["left_knee"],
                    "wrist": kpts["left_wrist"],
                })

        if pull_samples:
            setup_window = pull_samples[:max(1, len(pull_samples) // 3)]
            setup_sample = max(setup_window, key=lambda sample: sample["hip"].y)
            early_window = [
                sample for sample in pull_samples
                if setup_sample["frame"].timestamp <= sample["frame"].timestamp <= setup_sample["frame"].timestamp + 2.0
            ]

            worst_early_sample = None
            worst_hip_shoulder_gap = 0.0
            for sample in early_window:
                hip_rise = setup_sample["hip"].y - sample["hip"].y
                shoulder_rise = setup_sample["shoulder"].y - sample["shoulder"].y
                wrist_rise = setup_sample["wrist"].y - sample["wrist"].y

                if hip_rise >= 0.04 and wrist_rise <= 0.08:
                    hip_shoulder_gap = hip_rise - shoulder_rise
                    if hip_shoulder_gap > worst_hip_shoulder_gap:
                        worst_hip_shoulder_gap = hip_shoulder_gap
                        worst_early_sample = sample

            early_sync_ok = worst_hip_shoulder_gap <= 0.06
            metrics.append({
                "label": "起拉早期髋肩同步",
                "value": round(worst_hip_shoulder_gap, 3),
                "ideal": "≤0.06",
                "status": "正常" if early_sync_ok else "偏差"
            })
            if not early_sync_ok and worst_early_sample:
                score -= 25
                issues.append({
                    "time": worst_early_sample["frame"].timestamp,
                    "issue": (
                        "起拉早期髋部抬起过快。杠铃尚未明显离地时，髋部已经先于肩部上移，"
                        "容易把发力转移到下背部。"
                    ),
                    "severity": "high"
                })

        mid_pull_idx = -1
        for idx, frame in enumerate(poses):
            kpts = frame.keypoints
            if "left_wrist" in kpts and "left_knee" in kpts:
                if abs(kpts["left_wrist"].y - kpts["left_knee"].y) < 0.05:
                    mid_pull_idx = idx
                    break

        if mid_pull_idx != -1:
            mid_frame = poses[mid_pull_idx]
            kpts = mid_frame.keypoints
            if "left_shoulder" in kpts and "left_hip" in kpts and "left_knee" in kpts:
                shoulder = kpts["left_shoulder"]
                hip = kpts["left_hip"]
                knee = kpts["left_knee"]

                if is_point_visible(shoulder) and is_point_visible(hip) and is_point_visible(knee):
                    shoulder_ok = shoulder.y <= hip.y
                    metrics.append({
                        "label": "拉起中段肩髋位置",
                        "value": "肩高于髋" if shoulder_ok else "肩低于髋",
                        "ideal": "肩高于或平于髋",
                        "status": "正常" if shoulder_ok else "偏差"
                    })
                    if not shoulder_ok:
                        has_early_hip_rise_issue = any("髋部抬起过快" in issue["issue"] for issue in issues)
                        if not has_early_hip_rise_issue:
                            score -= 25
                            issues.append({
                                "time": mid_frame.timestamp,
                                "issue": "起步髋部抬起过快（先撅屁股后拉杠）。导致杠铃过膝时，您的肩膀高度低于臀部，极易对下背部造成损伤。",
                                "severity": "high"
                            })

        min_shoulder_y = float('inf')
        lockout_idx = -1
        for idx, frame in enumerate(poses):
            if "left_shoulder" in frame.keypoints:
                s_y = frame.keypoints["left_shoulder"].y
                if s_y < min_shoulder_y:
                    min_shoulder_y = s_y
                    lockout_idx = idx

        if lockout_idx != -1:
            lockout_frame = poses[lockout_idx]
            kpts = lockout_frame.keypoints
            if "left_hip" in kpts and "left_knee" in kpts and "left_ankle" in kpts:
                hip = kpts["left_hip"]
                knee = kpts["left_knee"]
                ankle = kpts["left_ankle"]

                if is_point_visible(hip) and is_point_visible(knee) and is_point_visible(ankle):
                    leg_angle = calculate_angle(hip, knee, ankle, use_z=False)
                    metrics.append({
                        "label": "顶部锁定腿部角度",
                        "value": int(leg_angle),
                        "unit": "°",
                        "ideal": ">155°",
                        "status": "正常" if leg_angle >= 155 else "偏差"
                    })
                    if leg_angle < 155:
                        score -= 15
                        issues.append({
                            "time": lockout_frame.timestamp,
                            "issue": "顶峰未完全锁定。动作最高点时，您的髋部或膝盖没有完全伸直。",
                            "severity": "medium"
                        })

        if score < 0:
            score = 0
        return score, issues, metrics


class BenchPressStrategy(BaseActionStrategy):
    def evaluate(self, poses: List[FramePose]) -> Tuple[int, List[Dict[str, Any]], List[Dict[str, Any]]]:
        issues = []
        score = 100
        metrics = []

        if len(poses) < 10:
            return 0, [{"time": 0, "issue": "视频太短或未检测到人体骨架。", "severity": "high"}], []

        arm_samples = []
        for frame in poses:
            kpts = frame.keypoints
            sides = []
            wrist_ys = []
            for side in ("left", "right"):
                names = [f"{side}_shoulder", f"{side}_elbow", f"{side}_wrist"]
                if all(name in kpts and _is_visible_in_frame(kpts[name]) for name in names):
                    sides.append(side)
                    wrist_ys.append(kpts[f"{side}_wrist"].y)

            if sides:
                arm_samples.append({
                    "frame": frame,
                    "sides": sides,
                    "wrist_y": sum(wrist_ys) / len(wrist_ys),
                })

        if not arm_samples:
            return 50, [{"time": 0, "issue": "无法清晰捕捉到卧推关键关节（肩/肘/腕）。", "severity": "high"}], []

        bottom_sample = max(arm_samples, key=lambda sample: sample["wrist_y"])
        frame = bottom_sample["frame"]
        kpts = frame.keypoints
        t = frame.timestamp

        side_angles = []
        for side in bottom_sample["sides"]:
            names = [f"{side}_shoulder", f"{side}_elbow", f"{side}_wrist"]
            side_angles.append((
                side,
                calculate_angle(kpts[names[0]], kpts[names[1]], kpts[names[2]]),
            ))

        if side_angles:
            primary_side, elbow_angle = min(side_angles, key=lambda item: abs(item[1] - 90))
            primary_side_label = "左" if primary_side == "left" else "右"
            metrics.append({
                "label": "最低点肘部角度",
                "value": int(elbow_angle),
                "unit": "°",
                "ideal": "70°~110°",
                "status": "正常" if 70 <= elbow_angle <= 110 else "偏差"
            })
            if not (70 <= elbow_angle <= 110):
                score -= 15
                issues.append({
                    "time": t,
                    "issue": f"下放深度不对，{primary_side_label}侧肘角为 {int(elbow_angle)}°，应在 70°~110° 之间。",
                    "severity": "medium",
                })

        angles_by_side = dict(side_angles)
        if "left" in angles_by_side and "right" in angles_by_side:
            left_angle = angles_by_side["left"]
            right_angle = angles_by_side["right"]
            diff = abs(left_angle - right_angle)
            metrics.append({
                "label": "双侧肘角差",
                "value": int(diff),
                "unit": "°",
                "ideal": "<20°",
                "status": "正常" if diff < 20 else "偏差"
            })
            if diff > 20:
                score -= 10
                issues.append({"time": t, "issue": "两侧发力不均，左右肘角差超过 20°。", "severity": "medium"})

        if score < 0:
            score = 0
        return score, issues, metrics


class PullUpStrategy(BaseActionStrategy):
    def evaluate(self, poses: List[FramePose]) -> Tuple[int, List[Dict[str, Any]], List[Dict[str, Any]]]:
        issues = []
        score = 100
        metrics = []

        if len(poses) < 10:
            return 0, [{"time": 0, "issue": "视频太短或未检测到人体骨架。", "severity": "high"}], []

        def average_y(kpts: Dict[str, Point], names: list[str], *, threshold: float = 0.5) -> float:
            values = [
                kpts[name].y
                for name in names
                if name in kpts and is_point_visible(kpts[name], threshold=threshold)
            ]
            return sum(values) / len(values) if values else 0.5

        def shoulder_y(i):
            return average_y(poses[i].keypoints, ["left_shoulder", "right_shoulder"])

        def arm_angles(kpts: Dict[str, Point]) -> list[float]:
            angles = []
            for side in ("left", "right"):
                names = [f"{side}_shoulder", f"{side}_elbow", f"{side}_wrist"]
                if all(name in kpts and is_point_visible(kpts[name]) for name in names):
                    angles.append(calculate_angle(kpts[names[0]], kpts[names[1]], kpts[names[2]]))
            return angles

        top_idx = min(range(len(poses)), key=shoulder_y)
        bottom_idx = max(range(len(poses)), key=shoulder_y)

        top_kpts = poses[top_idx].keypoints
        t_top = poses[top_idx].timestamp
        top_angles = arm_angles(top_kpts)
        top_shoulder_y = average_y(top_kpts, ["left_shoulder", "right_shoulder"])
        top_wrist_y = average_y(top_kpts, ["left_wrist", "right_wrist"], threshold=0.5)
        top_height_gap = top_shoulder_y - top_wrist_y
        top_height_ok = top_height_gap <= 0.02

        metrics.append({
            "label": "顶部肩腕高度差",
            "value": round(top_height_gap, 3),
            "ideal": "≤0.02",
            "status": "正常" if top_height_ok else "偏差"
        })

        top_elbow_ok = True
        if top_angles:
            top_elbow_angle = min(top_angles)
            metrics.append({
                "label": "顶部肘角",
                "value": int(top_elbow_angle),
                "unit": "°",
                "ideal": "≤110°",
                "status": "正常" if top_elbow_angle <= 110 else "偏差"
            })
            top_elbow_ok = top_elbow_angle <= 110

        if not top_height_ok or not top_elbow_ok:
            score -= 20
            issues.append({
                "time": t_top,
                "issue": (
                    "未拉到位，顶部肩膀与手腕高度差为 "
                    f"{top_height_gap:.3f}，顶部肘角为 "
                    f"{int(top_elbow_angle) if top_angles else '未知'}°。"
                ),
                "severity": "high"
            })

        bot_kpts = poses[bottom_idx].keypoints
        t_bot = poses[bottom_idx].timestamp
        bottom_angles = arm_angles(bot_kpts)
        if bottom_angles:
            bot_elbow_angle = max(bottom_angles)
            metrics.append({
                "label": "底部伸展角",
                "value": int(bot_elbow_angle),
                "unit": "°",
                "ideal": "≥160°",
                "status": "正常" if bot_elbow_angle >= 160 else "偏差"
            })
            if bot_elbow_angle < 160:
                score -= 15
                issues.append({"time": t_bot, "issue": f"底部未完全伸展，肘角为 {int(bot_elbow_angle)}°，应 ≥ 160°。", "severity": "medium"})

        if score < 0:
            score = 0
        return score, issues, metrics


class BicepCurlStrategy(BaseActionStrategy):
    def evaluate(self, poses: List[FramePose]) -> Tuple[int, List[Dict[str, Any]], List[Dict[str, Any]]]:
        issues = []
        score = 100
        metrics = []

        if len(poses) < 10:
            return 0, [{"time": 0, "issue": "视频太短或未检测到人体骨架。", "severity": "high"}], []

        arm_samples: dict[str, list[dict[str, Any]]] = {"left": [], "right": []}
        torso_samples = []
        for idx, frame in enumerate(poses):
            kpts = frame.keypoints
            for side in ("left", "right"):
                names = [f"{side}_shoulder", f"{side}_elbow", f"{side}_wrist"]
                if all(name in kpts and is_point_visible(kpts[name], threshold=0.5) for name in names):
                    arm_samples[side].append({
                        "idx": idx,
                        "time": frame.timestamp,
                        "angle": calculate_angle(kpts[names[0]], kpts[names[1]], kpts[names[2]]),
                        "shoulder_x": kpts[names[0]].x,
                    })

                shoulder_name = f"{side}_shoulder"
                hip_name = f"{side}_hip"
                if (
                    shoulder_name in kpts
                    and hip_name in kpts
                    and _is_visible_in_frame(kpts[shoulder_name], threshold=0.5)
                    and _is_visible_in_frame(kpts[hip_name], threshold=0.5)
                ):
                    shoulder = kpts[shoulder_name]
                    hip = kpts[hip_name]
                    vertical_span = abs(hip.y - shoulder.y)
                    if vertical_span >= 0.05:
                        lean_angle = math.degrees(math.atan2(abs(shoulder.x - hip.x), vertical_span))
                        torso_samples.append({
                            "time": frame.timestamp,
                            "angle": lean_angle,
                        })

        visible_sides = [side for side, samples in arm_samples.items() if samples]
        if not visible_sides:
            return 50, [{"time": 0, "issue": "无法清晰捕捉到手臂关键关节（肩/肘/腕）。", "severity": "high"}], []

        active_side = max(
            visible_sides,
            key=lambda side: max(sample["angle"] for sample in arm_samples[side]) -
            min(sample["angle"] for sample in arm_samples[side]),
        )
        samples = arm_samples[active_side]

        top_sample = min(samples, key=lambda sample: sample["angle"])
        bottom_sample = max(samples, key=lambda sample: sample["angle"])

        top_angle = top_sample["angle"]
        metrics.append({
            "label": "顶部弯举角度",
            "value": int(top_angle),
            "unit": "°",
            "ideal": "≤70°",
            "status": "正常" if top_angle <= 70 else "偏差"
        })
        if top_angle > 70:
            score -= 20
            issues.append({"time": top_sample["time"], "issue": f"弯举幅度不足，顶部肘角为 {int(top_angle)}°，应 ≤ 70°。", "severity": "high"})

        bot_angle = bottom_sample["angle"]
        metrics.append({
            "label": "底部伸展角度",
            "value": int(bot_angle),
            "unit": "°",
            "ideal": "≥130°",
            "status": "正常" if bot_angle >= 130 else "偏差"
        })
        if bot_angle < 130:
            score -= 10
            issues.append({"time": bottom_sample["time"], "issue": f"底部未完全伸展，肘角为 {int(bot_angle)}°，应 ≥ 130°。", "severity": "low"})

        shoulder_xs = [sample["shoulder_x"] for sample in samples]
        if len(shoulder_xs) > 5:
            mean_x = sum(shoulder_xs) / len(shoulder_xs)
            std_x = (sum((x - mean_x) ** 2 for x in shoulder_xs) / len(shoulder_xs)) ** 0.5
            metrics.append({
                "label": "肩膀稳定性（X轴标准差）",
                "value": round(std_x, 3),
                "ideal": "≤0.08",
                "status": "正常" if std_x <= 0.08 else "偏差"
            })
            if std_x > 0.08:
                score -= 15
                issues.append({"time": poses[0].timestamp, "issue": f"身体借力过多，肩膀X轴标准差为 {std_x:.3f}，应 ≤ 0.08。", "severity": "medium"})

        if len(torso_samples) >= 5:
            sorted_torso_samples = sorted(torso_samples, key=lambda sample: sample["angle"])
            p90_idx = max(0, math.ceil(len(sorted_torso_samples) * 0.9) - 1)
            torso_sample = sorted_torso_samples[p90_idx]
            torso_angle = torso_sample["angle"]
            torso_lean_ok = torso_angle <= _BICEP_TORSO_LEAN_OK_DEG
            metrics.append({
                "label": "躯干倾斜角度（P90）",
                "value": int(torso_angle),
                "unit": "°",
                "ideal": f"≤{_BICEP_TORSO_LEAN_OK_DEG}°",
                "status": "正常" if torso_lean_ok else "偏差"
            })
            if not torso_lean_ok:
                severity = "high" if torso_angle >= _BICEP_TORSO_LEAN_HIGH_DEG else "medium"
                score -= 20 if severity == "high" else 10
                issues.append({
                    "time": torso_sample["time"],
                    "issue": f"弯举时躯干前倾或后仰偏大，代表性倾斜角约 {int(torso_angle)}°。请收紧核心、保持身体相对直立，避免用腰背摆动借力。",
                    "severity": severity
                })

        if score < 0:
            score = 0
        return score, issues, metrics


STRATEGY_MAP = {
    "深蹲": SquatStrategy,
    "硬拉": DeadliftStrategy,
    "卧推": BenchPressStrategy,
    "引体向上": PullUpStrategy,
    "二头弯举": BicepCurlStrategy,
}


def evaluate_action(
    poses: list[FramePose],
    action_type: str | None = None,
) -> tuple[int, list[dict], list[dict], str]:
    """
    Evaluates the exercise logic based on the detected poses.
    If action_type is provided, skip auto-classification and use it directly.
    Returns:
        tuple containing (score, issues_list, metrics_list, action_name)
    """
    if not poses:
        return 0, [{"time": 0, "issue": "No pose detected in video", "severity": "high"}], [], "Unknown"

    if action_type:
        action_name = action_type
        if action_name not in STRATEGY_MAP:
            raise ValueError(f"Unsupported action type: {action_name}")
        print(f"Using user-selected action type: {action_name}")
    else:
        action_name = "Unknown"

        ai_prediction = action_classifier.predict(poses)

        if ai_prediction:
            action_name = ai_prediction
            print(f"ActionClassifier predict: {action_name}")
        else:
            print("Falling back to heuristic action classification...")
            squat_votes = 0
            deadlift_votes = 0
            for pose in poses:
                keypoints = pose.keypoints
                if 'left_shoulder' in keypoints and 'left_wrist' in keypoints:
                    shoulder_y = keypoints['left_shoulder'].y
                    wrist_y = keypoints['left_wrist'].y
                    if wrist_y > shoulder_y + 0.2:
                        deadlift_votes += 1
                    else:
                        squat_votes += 1
            action_name = "深蹲" if squat_votes >= deadlift_votes else "硬拉"

    strategy_cls = STRATEGY_MAP.get(action_name, SquatStrategy)
    if action_name not in STRATEGY_MAP:
        print(f"警告: 未知动作 '{action_name}', 降级使用深蹲评估逻辑")

    score, issues, metrics = strategy_cls().evaluate(poses)

    # Append video-level summary metrics
    estimated_reps = _estimate_reps(poses, action_name)
    video_duration = poses[-1].timestamp if poses else 0.0

    metrics.append({
        "label": "视频时长",
        "value": round(video_duration, 1),
        "unit": "秒",
        "ideal": "—",
        "status": "—"
    })
    metrics.append({
        "label": "估算动作次数",
        "value": estimated_reps,
        "unit": "次",
        "ideal": "—",
        "status": "—"
    })

    return score, issues, metrics, action_name
