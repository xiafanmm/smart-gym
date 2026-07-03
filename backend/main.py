import uuid
import os
import shutil
from pathlib import Path
from typing import Dict
from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from services.pose_service import process_video_and_extract_poses
from services.storage_service import (
    complete_job,
    create_job,
    delete_job,
    delete_jobs_for_user,
    fail_job,
    get_job,
    init_db,
    list_jobs,
    update_job_progress,
)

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
init_db()

MAX_UPLOAD_BYTES = 50 * 1024 * 1024
UPLOAD_CHUNK_SIZE = 1024 * 1024
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".m4v", ".avi", ".mkv"}
SUPPORTED_ACTION_TYPES = ("深蹲", "硬拉", "卧推", "引体向上", "二头弯举")

# 挂载静态文件目录以向前端提供视频
app.mount("/static/uploads", StaticFiles(directory=UPLOAD_DIR), name="static_uploads")

# 用于存储视频处理状态和结果的内存字典
processing_jobs: Dict[str, dict] = {}

class HealthResponse(BaseModel):
    status: str
    message: str


def validate_video_upload(video: UploadFile) -> str:
    filename = video.filename or ""
    ext = os.path.splitext(filename)[1].lower()
    content_type = (video.content_type or "").lower()

    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported video format. Please upload MP4, MOV, WebM, M4V, AVI, or MKV.",
        )

    if content_type and not content_type.startswith("video/"):
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is not recognized as a video.",
        )

    return ext


def validate_action_type(action_type: str) -> str:
    normalized_action = (action_type or "").strip()
    if normalized_action not in SUPPORTED_ACTION_TYPES:
        supported = "、".join(SUPPORTED_ACTION_TYPES)
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported action type. Please select one of: {supported}.",
        )
    return normalized_action


async def save_upload_file(video: UploadFile, file_path: str) -> int:
    total_size = 0
    try:
        with open(file_path, "wb") as buffer:
            while chunk := await video.read(UPLOAD_CHUNK_SIZE):
                total_size += len(chunk)
                if total_size > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="Video file is too large. Maximum size is 50MB.",
                    )
                buffer.write(chunk)
    except Exception:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise

    return total_size


def delete_uploaded_files(jobs: list[dict]) -> int:
    upload_root = Path(UPLOAD_DIR).resolve()
    deleted_count = 0

    for job in jobs:
        stored_filename = job.get("stored_filename")
        if stored_filename:
            file_path = (upload_root / stored_filename).resolve()
            if upload_root in file_path.parents and file_path.is_file():
                file_path.unlink()
                deleted_count += 1

        video_id = job.get("video_id")
        if not video_id:
            continue

        keyframe_dir = (upload_root / "keyframes" / str(video_id)).resolve()
        if upload_root not in keyframe_dir.parents:
            continue
        if keyframe_dir.is_dir():
            deleted_count += sum(1 for path in keyframe_dir.rglob("*") if path.is_file())
            shutil.rmtree(keyframe_dir)

    return deleted_count

def process_video_task(video_id: str, file_path: str, action_type: str):
    try:
        def update_progress(p: int):
            if video_id in processing_jobs:
                processing_jobs[video_id]["progress"] = p
            update_job_progress(video_id, p)

        # 运行实际的 mediapipe 骨架提取
        poses = process_video_and_extract_poses(file_path, progress_callback=update_progress)

        # 运行评估引擎
        from services.evaluation_strategies import evaluate_action
        score, issues, metrics, detected_action = evaluate_action(poses, action_type=action_type)

        # 生成 AI 教练初始点评
        from services.keyframe_service import extract_keyframes
        from services.llm_service import generate_initial_assessment, generate_visual_assessment
        job_snapshot = {
            "detected_action": detected_action,
            "score": score,
            "issues": issues,
            "metrics": metrics,
        }
        initial_assessment = generate_initial_assessment(job_snapshot)
        visual_evidence = extract_keyframes(
            video_id=video_id,
            video_path=file_path,
            issues=issues,
            poses=poses,
            upload_dir=UPLOAD_DIR,
        )
        visual_assessment = generate_visual_assessment(job_snapshot, visual_evidence)

        video_url = f"/static/uploads/{os.path.basename(file_path)}"
        complete_job(
            video_id=video_id,
            poses=poses,
            score=score,
            issues=issues,
            metrics=metrics,
            initial_assessment=initial_assessment,
            detected_action=detected_action,
            visual_evidence=visual_evidence,
            visual_assessment=visual_assessment,
        )

        if video_id in processing_jobs:
            processing_jobs[video_id]["status"] = "completed"
            processing_jobs[video_id]["progress"] = 100
            processing_jobs[video_id]["poses"] = poses
            processing_jobs[video_id]["score"] = score
            processing_jobs[video_id]["issues"] = issues
            processing_jobs[video_id]["metrics"] = metrics
            processing_jobs[video_id]["initial_assessment"] = initial_assessment
            processing_jobs[video_id]["detected_action"] = detected_action
            processing_jobs[video_id]["video_url"] = video_url
            processing_jobs[video_id]["visual_evidence"] = visual_evidence
            processing_jobs[video_id]["visual_assessment"] = visual_assessment
            
    except Exception as e:
        error_message = str(e)
        print(f"Error processing video {video_id}: {error_message}")
        fail_job(video_id, error_message)
        if video_id in processing_jobs:
            processing_jobs[video_id]["status"] = "failed"
            processing_jobs[video_id]["error_message"] = error_message

@app.post("/api/upload")
async def upload_video(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(...),
    action_type: str = Form(...),
    user_id: str = Form("anonymous"),
):
    # 生成唯一的 ID
    video_id = str(uuid.uuid4())

    # 在本地保存视频
    action_type = validate_action_type(action_type)
    ext = validate_video_upload(video)
    stored_filename = f"{video_id}{ext}"
    file_path = os.path.join(UPLOAD_DIR, stored_filename)
    video_url = f"/static/uploads/{stored_filename}"

    await save_upload_file(video, file_path)

    create_job(
        video_id=video_id,
        original_filename=video.filename or "",
        stored_filename=stored_filename,
        action_type=action_type,
        video_url=video_url,
        user_id=user_id,
    )

    # 初始化任务进度追踪
    processing_jobs[video_id] = {
        "status": "processing",
        "progress": 0,
        "action_type": action_type,
        "video_url": video_url,
        "poses": [],
        "visual_evidence": [],
        "visual_assessment": "",
    }

    # 在后台开始处理
    background_tasks.add_task(process_video_task, video_id, file_path, action_type)

    return {"video_id": video_id, "message": "Upload successful"}

@app.get("/api/process/status/{video_id}")
async def get_process_status(video_id: str):
    job = processing_jobs.get(video_id) or get_job(video_id)
    if not job:
        return {"status": "failed", "progress": 0, "message": "Video not found"}
        
    # 仅返回状态的元信息（不要每秒向前端发送庞大的骨骼坐标列表）
    payload = {
        "status": job["status"],
        "progress": job.get("progress", 0)
    }
    if job["status"] == "failed":
        payload["message"] = job.get("error_message") or "Video processing failed"
    return payload

@app.get("/api/video/{video_id}/report")
async def get_video_report(video_id: str):
    # 返回完整的评估和骨骼坐标数据
    job = get_job(video_id) or processing_jobs.get(video_id)
    if not job or job["status"] != "completed":
        return {"error": "Report not ready or missing"}
    
    return {
        "video_url": job["video_url"],
        "poses": job["poses"],
        "score": job.get("score", 0),
        "issues": job.get("issues", []),
        "metrics": job.get("metrics", []),
        "initial_assessment": job.get("initial_assessment", ""),
        "visual_evidence": job.get("visual_evidence", []),
        "visual_assessment": job.get("visual_assessment", ""),
        "detected_action": job.get("detected_action", "Unknown")
    }

@app.get("/api/videos/history")
async def get_video_history(limit: int = 50, user_id: str | None = None):
    return {"items": list_jobs(limit=limit, user_id=user_id)}

@app.delete("/api/video/{video_id}")
async def delete_video(video_id: str, user_id: str | None = None):
    if user_id is None:
        raise HTTPException(status_code=400, detail="Missing user_id")

    deleted_job = delete_job(video_id, user_id=user_id)
    if deleted_job is None:
        raise HTTPException(status_code=404, detail="Video history item not found")

    processing_jobs.pop(video_id, None)
    deleted_files = delete_uploaded_files([deleted_job])
    return {"deleted": 1, "deleted_files": deleted_files}

@app.delete("/api/videos/history")
async def clear_video_history(user_id: str | None = None):
    if user_id is None:
        raise HTTPException(status_code=400, detail="Missing user_id")

    deleted_jobs = delete_jobs_for_user(user_id)
    for job in deleted_jobs:
        processing_jobs.pop(job["video_id"], None)

    deleted_files = delete_uploaded_files(deleted_jobs)
    return {"deleted": len(deleted_jobs), "deleted_files": deleted_files}

class ChatRequest(BaseModel):
    chat_history: list[dict[str, str]]

@app.post("/api/video/{video_id}/chat")
async def chat_with_coach(video_id: str, request: ChatRequest):
    job = get_job(video_id) or processing_jobs.get(video_id)
    if not job:
        raise HTTPException(status_code=404, detail="Video report not found")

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
