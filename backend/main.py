import asyncio
import uuid
import os
import shutil
from typing import Dict
from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from services.pose_service import process_video_and_extract_poses

app = FastAPI(title="Smart Gym API")

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 确保上传目录存在
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# 挂载静态文件目录以向前端提供视频
app.mount("/static/uploads", StaticFiles(directory=UPLOAD_DIR), name="static_uploads")

# 用于存储视频处理状态和结果的内存字典
processing_jobs: Dict[str, dict] = {}

class HealthResponse(BaseModel):
    status: str
    message: str

def process_video_task(video_id: str, file_path: str, action_type: str):
    try:
        def update_progress(p: int):
            if video_id in processing_jobs:
                processing_jobs[video_id]["progress"] = p

        # 运行实际的 mediapipe 骨架提取
        poses = process_video_and_extract_poses(file_path, progress_callback=update_progress)

        # 运行评估引擎
        from services.evaluation_strategies import evaluate_action
        score, issues, metrics, detected_action = evaluate_action(poses, action_type=action_type)

        # 生成 AI 教练初始点评
        from services.llm_service import generate_initial_assessment
        job_snapshot = {
            "detected_action": detected_action,
            "score": score,
            "issues": issues,
            "metrics": metrics,
        }
        initial_assessment = generate_initial_assessment(job_snapshot)

        if video_id in processing_jobs:
            processing_jobs[video_id]["status"] = "completed"
            processing_jobs[video_id]["progress"] = 100
            processing_jobs[video_id]["poses"] = poses
            processing_jobs[video_id]["score"] = score
            processing_jobs[video_id]["issues"] = issues
            processing_jobs[video_id]["metrics"] = metrics
            processing_jobs[video_id]["initial_assessment"] = initial_assessment
            processing_jobs[video_id]["detected_action"] = detected_action
            processing_jobs[video_id]["video_url"] = f"/static/uploads/{os.path.basename(file_path)}"
            
    except Exception as e:
        print(f"Error processing video {video_id}: {e}")
        if video_id in processing_jobs:
            processing_jobs[video_id]["status"] = "failed"

@app.post("/api/upload")
async def upload_video(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(...),
    action_type: str = Form(...),
):
    # 生成唯一的 ID
    video_id = str(uuid.uuid4())

    # 在本地保存视频
    ext = os.path.splitext(video.filename)[1]
    if not ext: ext = ".mp4"
    file_path = os.path.join(UPLOAD_DIR, f"{video_id}{ext}")

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(video.file, buffer)

    # 初始化任务进度追踪
    processing_jobs[video_id] = {
        "status": "processing",
        "progress": 0,
        "action_type": action_type,
        "video_url": "",
        "poses": []
    }

    # 在后台开始处理
    background_tasks.add_task(process_video_task, video_id, file_path, action_type)

    return {"video_id": video_id, "message": "Upload successful"}

@app.get("/api/process/status/{video_id}")
async def get_process_status(video_id: str):
    job = processing_jobs.get(video_id)
    if not job:
        return {"status": "failed", "message": "Video not found"}
        
    # 仅返回状态的元信息（不要每秒向前端发送庞大的骨骼坐标列表）
    return {
        "status": job["status"],
        "progress": job.get("progress", 0)
    }

@app.get("/api/video/{video_id}/report")
async def get_video_report(video_id: str):
    # 返回完整的评估和骨骼坐标数据
    job = processing_jobs.get(video_id)
    if not job or job["status"] != "completed":
        return {"error": "Report not ready or missing"}
    
    return {
        "video_url": job["video_url"],
        "poses": job["poses"],
        "score": job.get("score", 0),
        "issues": job.get("issues", []),
        "metrics": job.get("metrics", []),
        "initial_assessment": job.get("initial_assessment", ""),
        "detected_action": job.get("detected_action", "Unknown")
    }

class ChatRequest(BaseModel):
    chat_history: list[dict[str, str]]

@app.post("/api/video/{video_id}/chat")
async def chat_with_coach(video_id: str, request: ChatRequest):
    if video_id not in processing_jobs:
        raise HTTPException(status_code=404, detail="Video report not found")
        
    job = processing_jobs[video_id]
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail="Video analysis not complete yet")
        
    # 在本地内联导入以避免任何可能出现的循环依赖
    from services.llm_service import generate_coach_reply
    
    reply = generate_coach_reply(job, request.chat_history)
    return {"reply": reply}

@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    return {"status": "ok", "message": "Smart Gym Backend is running!"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
