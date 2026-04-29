from pydantic import BaseModel
from typing import List, Dict, Tuple, Optional, Any

class Point(BaseModel):
    x: float
    y: float
    z: float
    visibility: float

class FramePose(BaseModel):
    timestamp: float # 单位为秒
    keypoints: Dict[str, Point] # 按生理学部位名称映射，例如 'left_shoulder'

class VideoAnalysisResult(BaseModel):
    video_id: str
    status: str # 状态：'uploading'（上传中）, 'processing'（处理中）, 'completed'（已完成）, 'failed'（失败）
    poses: Optional[List[FramePose]] = []
    issues: Optional[List[Dict[str, Any]]] = [] # 动作中检测到的错误问题
    score: Optional[int] = 100
    llm_advice: Optional[str] = ""
