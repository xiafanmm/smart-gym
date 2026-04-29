import math
from typing import Dict
from models import Point

def calculate_angle(p1: Point, p2: Point, p3: Point, use_z: bool = False) -> float:
    """
    计算三个点之间的夹角（度），以 p2 为顶点。
    如果 use_z 为 False，则计算在 XY 平面上的二维投影夹角。
    """
    if use_z:
        # 完整 3D 角度（可能会因为摄像头角度而产生噪声）
        v1 = [p1.x - p2.x, p1.y - p2.y, p1.z - p2.z]
        v2 = [p3.x - p2.x, p3.y - p2.y, p3.z - p2.z]
    else:
        # 二维角度（对于单 RGB 摄像头的估计通常更可靠）
        v1 = [p1.x - p2.x, p1.y - p2.y]
        v2 = [p3.x - p2.x, p3.y - p2.y]

    dot_product = sum(a * b for a, b in zip(v1, v2))
    mag1 = math.sqrt(sum(a**2 for a in v1))
    mag2 = math.sqrt(sum(b**2 for b in v2))

    if mag1 == 0 or mag2 == 0:
        return 0.0

    # 避免由于浮点精度问题导致的超出数学定义域错误
    cos_angle = max(-1.0, min(1.0, dot_product / (mag1 * mag2)))
    
    angle_rad = math.acos(cos_angle)
    return math.degrees(angle_rad)

def is_point_visible(point: Point, threshold: float = 0.6) -> bool:
    return point.visibility >= threshold

def get_midpoint(p1: Point, p2: Point) -> Point:
    """返回两个关键点之间的中点。"""
    return Point(
        x=(p1.x + p2.x) / 2.0,
        y=(p1.y + p2.y) / 2.0,
        z=(p1.z + p2.z) / 2.0,
        visibility=min(p1.visibility, p2.visibility)
    )
