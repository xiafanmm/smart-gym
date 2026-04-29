import os
from typing import List, Dict, Any
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

QWEN_API_KEY = os.getenv("QWEN_API_KEY")
QWEN_BASE_URL = os.getenv("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")

if QWEN_API_KEY:
    client = OpenAI(
        api_key=QWEN_API_KEY,
        base_url=QWEN_BASE_URL,
    )
else:
    client = None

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


def generate_initial_assessment(job: dict) -> str:
    """
    视频分析完成后自动调用一次，生成结构化的AI教练总结。
    返回 2~4 句话的总结，不需要用户提问。
    """
    if not client:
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
        response = client.chat.completions.create(
            model="qwen-turbo-2025-07-15",
            messages=[
                {"role": "system", "content": COACH_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=300,
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"LLM initial assessment error: {e}")
        return f"AI 教练点评生成失败：{str(e)}"


def generate_coach_reply(report_data: Dict[str, Any], chat_history: List[Dict[str, str]]) -> str:
    """
    使用兼容 OpenAI 的 API 调用通义千问 (Qwen) LLM。
    `chat_history` 应该是一个字典列表，例如 [{"role": "user", "content": "..."}, ...]
    """
    if not client:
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
        response = client.chat.completions.create(
            model="qwen-turbo-2025-07-15",
            messages=messages,
            temperature=0.7,
            max_tokens=800,
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"LLM Error: {e}")
        return f"教练嗓子哑了（大模型接口请求失败）：{str(e)}"
