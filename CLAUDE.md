## 项目概述

**项目名称**：Smart Gym — AI 智能健身教练系统
**课题全称**：基于计算机视觉与大语言模型的运动姿态实时评估系统
**性质**：研究生小组作业，多人协作

用户上传健身训练视频，系统自动提取人体骨架、识别动作类型、基于规则引擎评分，并由 LLM 生成个性化教练点评，支持多轮对话追问。

## 技术架构

经典四层架构（Presentation → Interface → Business → Data），前后端分离。

| 层级 | 技术栈 | 说明 |
|------|--------|------|
| 前端 | React 18 + Vite + Tailwind CSS | 组件化 UI，暗色主题 |
| 后端 | FastAPI + Python 3.11 + SQLite | 异步 REST API，视频分析结果持久化 |
| 模型/CV | MediaPipe PoseLandmarker (Lite) + ONNX Runtime | 33 关键点骨架提取 + 动作分类 |
| LLM | 通义千问 qwen-turbo（OpenAI 兼容 API，通过 yunwu.ai 代理） | AI 教练对话 |

## 目录结构

```
gym/
├── frontend/             # React 前端
│   └── src/
│       ├── App.jsx           # 路由状态机 (upload → analyzing → dashboard)
│       └── components/
│           ├── UploadVideo.jsx    # 视频上传 + 动作类型选择
│           ├── BackendStatus.jsx  # 顶部后端健康状态指示
│           ├── Analyzing.jsx      # 进度轮询
│           ├── Dashboard.jsx      # 报告主页
│           ├── History.jsx        # 历史报告列表
│           ├── VideoPlayer.jsx    # 视频播放 + Canvas 骨架渲染（帧间插值）
│           └── AICoachChat.jsx    # 多轮 AI 对话
├── backend/              # FastAPI 后端
│   ├── main.py               # API 路由（/upload, /status, /report, /chat）
│   ├── models.py             # Pydantic 数据模型（Point, FramePose, VideoAnalysisResult）
│   └── services/
│       ├── pose_service.py           # MediaPipe 骨架提取 + EMA 时序平滑
│       ├── evaluation_strategies.py  # 策略模式评估引擎（6 种核心动作策略类）
│       ├── geometry_utils.py         # 几何计算（三点夹角等）
│       ├── action_classifier.py      # ONNX 动作分类器（当前为降级模式）
│       ├── storage_service.py        # SQLite 任务与报告持久化
│       └── llm_service.py           # 通义千问集成（初始点评 + 多轮对话）
├── training/             # 模型训练相关
│   ├── stgcn_custom.py       # MMAction2 ST-GCN 训练配置（可能弃用）
│   └── prepare_dataset.py    # MediaPipe JSON → MMAction2 pkl 格式转换
└── README.md             # 部署指南
```

## 核心设计

- **策略模式**：`BaseActionStrategy` 抽象基类，6 个核心动作策略子类（深蹲、硬拉、卧推、俯卧撑、引体向上、二头弯举），通过 `STRATEGY_MAP` 动态选择
- **异步处理**：视频上传后立即返回 `video_id`，后台 BackgroundTasks 处理，前端轮询 `/status`
- **SQLite 持久化**：任务状态、评分报告、骨架数据、错误信息落库，后端重启后仍可访问历史报告
- **本地匿名标识**：前端通过 localStorage 生成 `client_id`，上传和历史列表按本地浏览器隔离
- **历史进步概览**：历史页基于已完成报告展示平均分、最佳成绩、最近变化、评分趋势和动作分布
- **历史清理**：历史页支持删除单条记录或清空当前浏览器历史，并同步清理本地上传视频文件
- **联调状态指示**：前端顶部轮询 `/api/health`，显示后端在线/离线状态
- **规则引擎 + LLM 联合**：规则引擎输出结构化 metrics/issues，LLM 基于结构化数据生成自然语言点评（避免将原始坐标喂给 LLM）
- **EMA 平滑**：α=0.4 的指数移动平均 + 低置信度帧冻结，消除 MediaPipe 检测噪声
- **Rep 计数**：均值过零点法估算动作次数

## API 端点

| Method | Endpoint | 功能 |
|--------|----------|------|
| POST | `/api/upload` | 上传视频，返回 video_id |
| GET | `/api/process/status/{id}` | 查询处理进度 |
| GET | `/api/video/{id}/report` | 获取完整评估报告 + 骨架数据 |
| POST | `/api/video/{id}/chat` | AI 教练多轮对话 |
| GET | `/api/videos/history` | 获取历史分析任务列表 |
| DELETE | `/api/video/{id}` | 删除当前浏览器的一条历史记录和本地视频 |
| DELETE | `/api/videos/history` | 清空当前浏览器的历史记录和本地视频 |
| GET | `/api/health` | 后端健康检查 |

## 小组分工维度

本项目为多人协作，涉及三个主要方向：

- **前端**：React 组件开发、历史报告列表、骨架 Canvas 渲染（帧间插值）、UI/UX 设计、进度轮询逻辑
- **后端**：FastAPI 路由设计、异步任务调度、评估策略引擎（策略模式 + 几何计算）、数据模型、LLM Prompt 工程
- **模型**：姿态估计算法选型与优化、动作分类模型训练、ONNX 导出与推理集成、数据集准备

## 运行方式

- 后端：`cd backend && uv sync && uv run uvicorn main:app --host 0.0.0.0 --port 8000 --reload`
- 前端：`cd frontend && npm run dev`（默认 http://localhost:5173）
- 后端需要 `backend/.env` 配置 `QWEN_API_KEY` 和 `QWEN_BASE_URL`

## 已知问题与待办方向

### 姿态估计（当前用 MediaPipe）

已知问题：在**背景复杂、人物存在遮挡**的场景下，MediaPipe 精度不足。
候选升级方案：
- **ViTPose** — 基于 Vision Transformer 的姿态估计，遮挡鲁棒性强
- **ScaleFormer** — 多尺度 Transformer 架构，对复杂背景表现更好

### 动作分类模型（当前为降级模式，无实际模型）

训练数据不足是主要约束。候选方案：
1. **CTR-GCN / ST-GCN++** — ST-GCN 升级版，MMAction2 原生支持，图卷积路线
2. **PoseC3D** — 骨架转热力图 + 3D-CNN，MMAction2 支持，通常优于图卷积
3. **轻量方案（1D-CNN / LSTM）** — 直接对关节角度时间序列分类，数据需求小
4. **公开健身数据集 / 预训练模型** — 尚未调研

最终方案需根据可获取的数据量决定。

### 用户系统（待开发）

已新增 SQLite 基础持久化、本地匿名 `client_id` 和历史进步概览，支持任务状态和报告结果落库，并按本地浏览器隔离历史列表。后续仍需要添加正式用户账户、更完整的长期训练曲线等产品化能力。

### 其他待办

- 单元测试覆盖（Strategy / geometry_utils）
