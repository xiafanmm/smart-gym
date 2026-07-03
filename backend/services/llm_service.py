import base64
import os
from pathlib import Path
from typing import List, Dict, Any
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

QWEN_API_KEY = os.getenv("QWEN_API_KEY")
QWEN_BASE_URL = os.getenv("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
QWEN_TEXT_MODEL = os.getenv("QWEN_TEXT_MODEL", "qwen-turbo").strip()
QWEN_TEXT_FALLBACK_MODEL = os.getenv("QWEN_TEXT_FALLBACK_MODEL", "qwen-turbo").strip()
QWEN_VISION_API_KEY = os.getenv("QWEN_VISION_API_KEY") or QWEN_API_KEY
QWEN_VISION_BASE_URL = os.getenv("QWEN_VISION_BASE_URL", QWEN_BASE_URL)
QWEN_VISION_MODEL = os.getenv("QWEN_VISION_MODEL", "qwen3.6-35b-a3b").strip()
QWEN_ENABLE_VISION = os.getenv("QWEN_ENABLE_VISION", "false").strip().lower() in {"1", "true", "yes", "on"}
BACKEND_DIR = Path(__file__).resolve().parents[1]
UPLOAD_DIR = BACKEND_DIR / "uploads"
STATIC_UPLOAD_PREFIX = "/static/uploads/"

if QWEN_API_KEY:
    text_client = OpenAI(
        api_key=QWEN_API_KEY,
        base_url=QWEN_BASE_URL,
    )
else:
    text_client = None

if QWEN_VISION_API_KEY:
    vision_client = OpenAI(
        api_key=QWEN_VISION_API_KEY,
        base_url=QWEN_VISION_BASE_URL,
    )
else:
    vision_client = None

client = text_client

COACH_SYSTEM_PROMPT = """你是一个世界顶级的力量举和健身教练（AI 智能教练）。
你的任务是根据用户的力量训练视频评估结果，为他们提供专业、鼓励、且直白的中文指导。

请遵循以下原则：
1. **专业且通俗**: 使用健身房中常见的术语（如"核心收紧"、"膝盖内扣"、"龟背"），但也要确保普通人能听懂。
2. **鼓励为主**: 即使动作错误很多，也要先肯定他们的努力。
3. **结合报告解答**: 你会收到一份系统的动作诊断报告数据，请直接引用里面的扣分项和关键指标数值，给出针对性建议（例如该拉伸哪块肌肉，或在下一个动作前想一句什么样的提示语）。
4. **简洁直接**: 不要长篇大论，多用分行和表情符号点缀，语言要有激情。

如果用户问到超出健身、饮食、运动康复之外的话题，请礼貌地以教练的口吻将话题引导回健身上。"""


def _build_metrics_text(metrics: list) -> str:
    """将 metrics 列表格式化为 LLM 可读的文字。"""
    if not metrics:
        return "（无关键指标数据）"
    lines = []
    for m in metrics:
        value_str = f"{m['value']}{m.get('unit', '')}"
        ideal_str = m.get('ideal', '')
        status_str = m.get('status', '')
        lines.append(f"  - {m['label']}: {value_str}（理想: {ideal_str}，状态: {status_str}）")
    return "\n".join(lines)


def _build_issues_text(issues: list) -> str:
    if not issues:
        return "  无明显缺陷。"
    lines = []
    for issue in issues:
        time_value = issue.get("time", 0)
        try:
            time_text = f"{float(time_value):.1f}s"
        except (TypeError, ValueError):
            time_text = "未知时间"
        lines.append(
            f"  - 第 {time_text}：{issue.get('issue', '')} (严重程度: {issue.get('severity', 'unknown')})"
        )
    return "\n".join(lines)


def _image_url_to_file_path(image_url: str) -> Path | None:
    if not image_url.startswith(STATIC_UPLOAD_PREFIX):
        return None

    upload_root = UPLOAD_DIR.resolve()
    relative_path = image_url.removeprefix(STATIC_UPLOAD_PREFIX).lstrip("/")
    file_path = (upload_root / relative_path).resolve()
    if upload_root not in file_path.parents:
        return None
    return file_path


def _keyframe_to_data_url(keyframe: dict[str, Any]) -> str | None:
    image_url = keyframe.get("image_url")
    if not image_url:
        return None

    file_path = _image_url_to_file_path(image_url)
    if file_path is None or not file_path.is_file():
        return None

    try:
        encoded = base64.b64encode(file_path.read_bytes()).decode("ascii")
    except OSError as exc:
        print(f"Vision keyframe read failed: {exc}")
        return None
    return f"data:image/jpeg;base64,{encoded}"


def _llm_error_message(context: str, exc: Exception) -> str:
    print(f"{context}: {exc}")
    return "AI 教练暂时无法连接模型服务，请检查 QWEN_API_KEY、QWEN_BASE_URL 和模型权限配置。"


def _text_model_candidates() -> list[str]:
    models = [QWEN_TEXT_MODEL, QWEN_TEXT_FALLBACK_MODEL]
    candidates: list[str] = []
    for model in models:
        if model and model not in candidates:
            candidates.append(model)
    return candidates


def _create_text_completion(*, messages: list[dict[str, Any]], temperature: float, max_tokens: int):
    last_error: Exception | None = None
    for model in _text_model_candidates():
        try:
            return text_client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:
            last_error = exc
            print(f"LLM text model {model} failed: {exc}")
    if last_error:
        raise last_error
    raise RuntimeError("No Qwen text model configured.")


def generate_initial_assessment(job: dict) -> str:
    """
    视频分析完成后自动调用一次，生成结构化的AI教练总结。
    返回 2~4 句话的总结，不需要用户提问。
    """
    if not text_client:
        return "AI 教练暂时离线（未配置 QWEN_API_KEY）。"

    action_name = job.get("detected_action", "未知动作")
    score = job.get("score", 0)
    issues = job.get("issues", [])
    metrics = job.get("metrics", [])

    issues_text = "\n".join([
        f"  - 第 {i['time']:.1f}s：{i['issue']} (严重程度: {i['severity']})"
        for i in issues
    ]) or "  无明显缺陷，动作堪称教科书！"

    metrics_text = _build_metrics_text(metrics)

    prompt = f"""以下是用户刚完成的 [{action_name}] 视频分析报告：

综合评分：{score}/100

关键指标测量值：
{metrics_text}

检测到的问题：
{issues_text}

请用 2~4 句话给出一份简短的AI教练点评，要求：
1. 先给出整体评价（结合评分和指标数值）
2. 点出最重要的 1~2 个改进点（引用具体数值）
3. 最后一句给出鼓励语
不要使用列表，直接用自然语言段落输出。"""

    try:
        response = _create_text_completion(
            messages=[
                {"role": "system", "content": COACH_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=300,
        )
        return response.choices[0].message.content
    except Exception as e:
        return _llm_error_message("LLM initial assessment error", e)


def generate_visual_assessment(job: dict, visual_evidence: list[dict[str, Any]]) -> str:
    """
    使用 Qwen-VL 类模型结合关键帧和结构化评估生成多模态点评。
    默认关闭；任何图片读取或 API 错误都不影响主分析流程。
    """
    if not QWEN_ENABLE_VISION or not QWEN_VISION_MODEL or not vision_client or not visual_evidence:
        return ""

    action_name = job.get("detected_action", "未知动作")
    score = job.get("score", 0)
    issues = job.get("issues", [])
    metrics = job.get("metrics", [])
    metrics_text = _build_metrics_text(metrics)
    issues_text = _build_issues_text(issues)

    content: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": f"""你是专业力量训练教练。下面给你一组训练视频关键帧、规则引擎评分、关键指标和问题时间点。请基于可见画面和结构化指标生成视觉教练点评。

要求：
1. 必须说明哪些判断来自画面，哪些判断来自规则指标。
2. 如果画面无法确认，不要编造。
3. 重点指出最影响安全和训练效果的 1-2 个问题。
4. 引用具体秒数和指标。
5. 输出中文，2-4 段，适合健身教练语气。

动作类型：{action_name}
综合评分：{score}/100

关键指标：
{metrics_text}

规则引擎扣分项：
{issues_text}
""",
        }
    ]

    attached_images = 0
    for index, keyframe in enumerate(visual_evidence, start=1):
        data_url = _keyframe_to_data_url(keyframe)
        if not data_url:
            continue

        time_value = keyframe.get("time", 0)
        try:
            time_text = f"{float(time_value):.1f}s"
        except (TypeError, ValueError):
            time_text = "未知时间"
        issue_text = keyframe.get("issue") or "代表性动作画面"
        severity = keyframe.get("severity", "unknown")
        content.append(
            {
                "type": "text",
                "text": f"关键帧 {index}：第 {time_text}，关联问题：{issue_text}，严重程度：{severity}。",
            }
        )
        content.append({"type": "image_url", "image_url": {"url": data_url}})
        attached_images += 1

    if attached_images == 0:
        return ""

    try:
        response = vision_client.chat.completions.create(
            model=QWEN_VISION_MODEL,
            messages=[
                {"role": "system", "content": "你是严谨的力量训练视觉分析教练，只根据可见画面和给定指标作判断。"},
                {"role": "user", "content": content},
            ],
            temperature=0.4,
            max_tokens=700,
        )
        return (response.choices[0].message.content or "").strip()
    except Exception as e:
        print(f"LLM visual assessment error: {e}")
        return ""


def generate_coach_reply(report_data: Dict[str, Any], chat_history: List[Dict[str, str]]) -> str:
    """
    使用兼容 OpenAI 的 API 调用通义千问 (Qwen) LLM。
    `chat_history` 应该是一个字典列表，例如 [{"role": "user", "content": "..."}, ...]
    """
    if not text_client:
        return "抱歉，我的大脑（AI 模型）还没有配置正确的访问密钥。请在后端 .env 中配置 QWEN_API_KEY。"

    action_name = report_data.get("detected_action", "未知动作")
    score = report_data.get("score", 0)
    issues = report_data.get("issues", [])
    metrics = report_data.get("metrics", [])

    issues_text = "\n".join([f"- 第 {i['time']} 秒处：{i['issue']} (风险评估: {i['severity']})" for i in issues])
    if not issues:
        issues_text = "动作堪称教科书，没有发现明显扣分项！"

    metrics_text = _build_metrics_text(metrics)

    context_message = f"""[系统环境信息：这份信息是用户当前的评估报告，请基于此进行最初的指导或回答追问]
* 动作类型：{action_name}
* 综合评分：{score}/100
* 关键指标测量值：
{metrics_text}
* 主要缺陷列表：
{issues_text}
"""

    messages = [{"role": "system", "content": COACH_SYSTEM_PROMPT}]

    if len(chat_history) > 0 and chat_history[0]["role"] == "user":
        first_user_msg = context_message + "\n\n用户的提问：" + chat_history[0]["content"]
        messages.append({"role": "user", "content": first_user_msg})
        messages.extend(chat_history[1:])
    else:
        messages.append({"role": "user", "content": context_message + "\n\n请主动针对这份报告给我一份简短的点评和改进建议。"})
        messages.extend(chat_history)

    try:
        response = _create_text_completion(
            messages=messages,
            temperature=0.7,
            max_tokens=800,
        )
        return response.choices[0].message.content
    except Exception as e:
        return _llm_error_message("LLM chat error", e)
