import cv2
import mediapipe as mp
import math
from typing import List, Dict, Any
from models import FramePose, Point

BaseOptions = mp.tasks.BaseOptions
PoseLandmarker = mp.tasks.vision.PoseLandmarker
PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
VisionRunningMode = mp.tasks.vision.RunningMode

# 将新的 PoseLandmarker 特征点映射回我们预期的名称
# 索引与老版 solutions 框架相同，但需要手动映射
LANDMARK_NAMES = [
    "nose", "left_eye_inner", "left_eye", "left_eye_outer", "right_eye_inner", "right_eye", "right_eye_outer",
    "left_ear", "right_ear", "mouth_left", "mouth_right",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_pinky", "right_pinky",
    "left_index", "right_index", "left_thumb", "right_thumb",
    "left_hip", "right_hip", "left_knee", "right_knee",
    "left_ankle", "right_ankle", "left_heel", "right_heel",
    "left_foot_index", "right_foot_index"
]

# EMA 平滑系数：0.0 = 完全使用历史，1.0 = 完全使用当前帧；0.4 是较平滑的值
_EMA_ALPHA = 0.4
# 最低可见度阈值，低于此值的关键点不更新（保留上一帧平滑值）
_VISIBILITY_THRESHOLD = 0.5


def _apply_ema(smoothed: dict, current: dict, alpha: float) -> dict:
    """对当前帧关键点做指数移动平均平滑，低置信度点只冻结坐标。"""
    result = {}
    for name, pt in current.items():
        if pt.visibility < _VISIBILITY_THRESHOLD and name in smoothed:
            # 坐标沿用上一帧以减少抖动，但保留当前低置信度，避免前端继续绘制幻觉点。
            prev = smoothed[name]
            result[name] = Point(
                x=prev.x,
                y=prev.y,
                z=prev.z,
                visibility=pt.visibility,
            )
        elif name in smoothed:
            prev = smoothed[name]
            result[name] = Point(
                x=alpha * pt.x + (1 - alpha) * prev.x,
                y=alpha * pt.y + (1 - alpha) * prev.y,
                z=alpha * pt.z + (1 - alpha) * prev.z,
                visibility=pt.visibility,
            )
        else:
            result[name] = pt
    return result


def process_video_and_extract_poses(video_path: str, progress_callback=None) -> list[FramePose]:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise Exception("Could not open video file.")

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps == 0 or math.isnan(fps):
        fps = 30.0

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    poses_timeline = []
    smoothed_keypoints: dict = {}  # 上一帧平滑后的关键点，用于 EMA

    # 配置地标检测器 (landmarker)
    options = PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path='pose_landmarker_lite.task'),
        running_mode=VisionRunningMode.VIDEO)

    with PoseLandmarker.create_from_options(options) as landmarker:
        frame_idx = 0
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            # 将 BGR 转换为 RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

            timestamp_ms = int((frame_idx / fps) * 1000)

            # 提取姿态
            result = landmarker.detect_for_video(mp_image, timestamp_ms)

            # result 包含 pose_landmarks 列表（每个检测到的人一个）。
            # 我们假设仅对单个人 [0] 进行追踪
            if result and result.pose_landmarks and len(result.pose_landmarks) > 0:
                landmarks = result.pose_landmarks[0]

                raw_keypoints: dict = {}
                for idx, landmark in enumerate(landmarks):
                    # 过滤掉人脸关键点 (0-10)
                    if idx > 10 and idx < len(LANDMARK_NAMES):
                        name = LANDMARK_NAMES[idx]
                        vis = getattr(landmark, 'visibility', 1.0)
                        presence = getattr(landmark, 'presence', 1.0)
                        visibility = vis if vis is not None else 1.0
                        presence_score = presence if presence is not None else 1.0
                        confidence = min(visibility, presence_score)
                        raw_keypoints[name] = Point(
                            x=landmark.x,
                            y=landmark.y,
                            z=landmark.z,
                            visibility=confidence
                        )

                # EMA 平滑
                smoothed_keypoints = _apply_ema(smoothed_keypoints, raw_keypoints, _EMA_ALPHA)

                timestamp_sec = frame_idx / fps

                poses_timeline.append(FramePose(
                    timestamp=timestamp_sec,
                    keypoints=smoothed_keypoints
                ))

            frame_idx += 1

            # 更新进度
            if progress_callback and total_frames > 0:
                if frame_idx % 15 == 0:
                    prog = int((frame_idx / total_frames) * 100)
                    progress_callback(prog)

    cap.release()
    return poses_timeline
