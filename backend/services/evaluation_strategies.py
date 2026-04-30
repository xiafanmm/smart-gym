from abc import ABC, abstractmethod
from typing import List, Dict, Any, Tuple

from models import FramePose, Point, VideoAnalysisResult

# Import the new ActionClassifier
from services.action_classifier import ActionClassifier
from services.geometry_utils import calculate_angle, is_point_visible

# Initialize the classifier globally (or dependency injection)
action_classifier = ActionClassifier()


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

        if "left_hip" in kpts and "left_knee" in kpts and "left_ankle" in kpts:
            hip = kpts["left_hip"]
            knee = kpts["left_knee"]
            ankle = kpts["left_ankle"]

            if is_point_visible(hip) and is_point_visible(knee):
                hip_below = hip.y >= knee.y
                metrics.append({
                    "label": "髋部深度",
                    "value": "低于膝盖" if hip_below else "高于膝盖",
                    "ideal": "低于膝盖",
                    "status": "达标" if hip_below else "不足"
                })
                if not hip_below:
                    score -= 15
                    issues.append({
                        "time": time_sec,
                        "issue": "下蹲深度不够（半蹲）。理想的标准深蹲中，您的髋部折痕应该低于膝盖的最高点。",
                        "severity": "medium"
                    })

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

        bottom_idx = max(range(len(poses)), key=lambda i: poses[i].keypoints.get("left_wrist", type('', (), {'y': -1})()).y)
        frame = poses[bottom_idx]
        kpts = frame.keypoints
        t = frame.timestamp

        if all(k in kpts for k in ["left_shoulder", "left_elbow", "left_wrist"]):
            elbow_angle = calculate_angle(kpts["left_shoulder"], kpts["left_elbow"], kpts["left_wrist"])
            metrics.append({
                "label": "最低点肘部角度",
                "value": int(elbow_angle),
                "unit": "°",
                "ideal": "70°~110°",
                "status": "正常" if 70 <= elbow_angle <= 110 else "偏差"
            })
            if not (70 <= elbow_angle <= 110):
                score -= 15
                issues.append({"time": t, "issue": f"下放深度不对，肘角为 {int(elbow_angle)}°，应在 70°~110° 之间。", "severity": "medium"})

        if all(k in kpts for k in ["right_shoulder", "right_elbow", "right_wrist", "left_shoulder", "left_elbow", "left_wrist"]):
            left_angle = calculate_angle(kpts["left_shoulder"], kpts["left_elbow"], kpts["left_wrist"])
            right_angle = calculate_angle(kpts["right_shoulder"], kpts["right_elbow"], kpts["right_wrist"])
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


class PushUpStrategy(BaseActionStrategy):
    def evaluate(self, poses: List[FramePose]) -> Tuple[int, List[Dict[str, Any]], List[Dict[str, Any]]]:
        issues = []
        score = 100
        metrics = []

        if len(poses) < 10:
            return 0, [{"time": 0, "issue": "视频太短或未检测到人体骨架。", "severity": "high"}], []

        bottom_idx = max(range(len(poses)), key=lambda i: poses[i].keypoints.get("left_shoulder", type('', (), {'y': -1})()).y)
        frame = poses[bottom_idx]
        kpts = frame.keypoints
        t = frame.timestamp

        if all(k in kpts for k in ["left_shoulder", "left_elbow", "left_wrist"]):
            elbow_angle = calculate_angle(kpts["left_shoulder"], kpts["left_elbow"], kpts["left_wrist"])
            metrics.append({
                "label": "最低点肘部角度",
                "value": int(elbow_angle),
                "unit": "°",
                "ideal": "≤110°",
                "status": "正常" if elbow_angle <= 110 else "偏差"
            })
            if elbow_angle > 110:
                score -= 15
                issues.append({"time": t, "issue": f"未下放到底，肘角为 {int(elbow_angle)}°，应 ≤ 110°。", "severity": "medium"})

        if all(k in kpts for k in ["left_shoulder", "left_hip", "left_ankle"]):
            body_angle = calculate_angle(kpts["left_shoulder"], kpts["left_hip"], kpts["left_ankle"])
            metrics.append({
                "label": "身体直线度",
                "value": int(body_angle),
                "unit": "°",
                "ideal": ">160°",
                "status": "正常" if body_angle > 160 else "偏差"
            })
            if body_angle <= 160:
                score -= 15
                issues.append({"time": t, "issue": f"身体不成直线，躯干角为 {int(body_angle)}°，应 > 160°。", "severity": "medium"})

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

        def wrist_y(i):
            return poses[i].keypoints.get("left_wrist", type('', (), {'y': 0.5})()).y

        top_idx = min(range(len(poses)), key=wrist_y)
        bottom_idx = max(range(len(poses)), key=wrist_y)

        top_kpts = poses[top_idx].keypoints
        t_top = poses[top_idx].timestamp
        if all(k in top_kpts for k in ["left_shoulder", "left_elbow", "left_wrist"]):
            top_elbow_angle = calculate_angle(top_kpts["left_shoulder"], top_kpts["left_elbow"], top_kpts["left_wrist"])
            metrics.append({
                "label": "顶部肘角",
                "value": int(top_elbow_angle),
                "unit": "°",
                "ideal": "<90°",
                "status": "正常" if top_elbow_angle < 90 else "偏差"
            })
            if top_elbow_angle >= 90:
                score -= 20
                issues.append({"time": t_top, "issue": f"未拉到位，下巴未过横杆，顶部肘角为 {int(top_elbow_angle)}°，应 < 90°。", "severity": "high"})

        bot_kpts = poses[bottom_idx].keypoints
        t_bot = poses[bottom_idx].timestamp
        if all(k in bot_kpts for k in ["left_shoulder", "left_elbow", "left_wrist"]):
            bot_elbow_angle = calculate_angle(bot_kpts["left_shoulder"], bot_kpts["left_elbow"], bot_kpts["left_wrist"])
            metrics.append({
                "label": "底部伸展角",
                "value": int(bot_elbow_angle),
                "unit": "°",
                "ideal": ">160°",
                "status": "正常" if bot_elbow_angle > 160 else "偏差"
            })
            if bot_elbow_angle <= 160:
                score -= 15
                issues.append({"time": t_bot, "issue": f"底部未完全伸展，肘角为 {int(bot_elbow_angle)}°，应 > 160°。", "severity": "medium"})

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

        def wrist_y(i):
            return poses[i].keypoints.get("left_wrist", type('', (), {'y': 0.5})()).y

        top_idx = min(range(len(poses)), key=wrist_y)
        bottom_idx = max(range(len(poses)), key=wrist_y)

        top_kpts = poses[top_idx].keypoints
        t_top = poses[top_idx].timestamp
        if all(k in top_kpts for k in ["left_shoulder", "left_elbow", "left_wrist"]):
            top_angle = calculate_angle(top_kpts["left_shoulder"], top_kpts["left_elbow"], top_kpts["left_wrist"])
            metrics.append({
                "label": "顶部弯举角度",
                "value": int(top_angle),
                "unit": "°",
                "ideal": "<60°",
                "status": "正常" if top_angle < 60 else "偏差"
            })
            if top_angle >= 60:
                score -= 20
                issues.append({"time": t_top, "issue": f"弯举幅度不足，顶部肘角为 {int(top_angle)}°，应 < 60°。", "severity": "high"})

        bot_kpts = poses[bottom_idx].keypoints
        t_bot = poses[bottom_idx].timestamp
        if all(k in bot_kpts for k in ["left_shoulder", "left_elbow", "left_wrist"]):
            bot_angle = calculate_angle(bot_kpts["left_shoulder"], bot_kpts["left_elbow"], bot_kpts["left_wrist"])
            metrics.append({
                "label": "底部伸展角度",
                "value": int(bot_angle),
                "unit": "°",
                "ideal": ">160°",
                "status": "正常" if bot_angle > 160 else "偏差"
            })
            if bot_angle <= 160:
                score -= 10
                issues.append({"time": t_bot, "issue": f"底部未完全伸展，肘角为 {int(bot_angle)}°，应 > 160°。", "severity": "low"})

        shoulder_xs = [p.keypoints["left_shoulder"].x for p in poses if "left_shoulder" in p.keypoints]
        if len(shoulder_xs) > 5:
            mean_x = sum(shoulder_xs) / len(shoulder_xs)
            std_x = (sum((x - mean_x) ** 2 for x in shoulder_xs) / len(shoulder_xs)) ** 0.5
            metrics.append({
                "label": "肩膀稳定性（X轴标准差）",
                "value": round(std_x, 3),
                "ideal": "≤0.04",
                "status": "正常" if std_x <= 0.04 else "偏差"
            })
            if std_x > 0.04:
                score -= 15
                issues.append({"time": poses[0].timestamp, "issue": f"身体借力过多，肩膀X轴标准差为 {std_x:.3f}，应 ≤ 0.04。", "severity": "medium"})

        if score < 0:
            score = 0
        return score, issues, metrics


STRATEGY_MAP = {
    "深蹲": SquatStrategy,
    "硬拉": DeadliftStrategy,
    "卧推": BenchPressStrategy,
    "俯卧撑": PushUpStrategy,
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
