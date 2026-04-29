# AI 智能健身教练系统 — 中期进度汇报

> **课题名称**：基于计算机视觉与大语言模型的运动姿态实时评估系统
> **汇报人**：[你的名字]
> **日期**：[汇报日期]

---

## Slide 1｜封面

**AI 智能健身教练系统**

> *"让每一个普通人都能享受到专业教练级的动作指导"*

**核心关键词**：计算机视觉 · 姿态估计 · 软件设计模式 · 大语言模型

---

## Slide 2｜目录

1. 项目背景与需求分析
2. 系统架构设计
3. 软件设计模式的应用
4. 核心模块实现
5. 功能演示
6. 技术难点与解决方案
7. 后续计划

---

## Slide 3｜项目背景与需求分析

### 问题痛点

- 健身训练中动作错误极为普遍，但**私人教练成本高昂**（均价 300–500 元/小时）
- 自我录像难以客观评估：肉眼无法精确判断膝盖角度、躯干前倾程度等数据
- 现有 App 仅提供动作教程，**缺乏针对用户真实视频的个性化反馈**

### 需求分析（功能性 vs 非功能性）

| 类型 | 需求条目 |
|------|----------|
| **功能性需求** | 视频上传、骨架提取、动作识别、评分报告、AI 对话 |
| **非功能性需求** | 响应时延（处理进度可视化）、可扩展性（支持新动作）、可维护性 |

### 用例描述（Use Case）

```
Actor: 用户
主成功场景：
  1. 用户上传训练视频，选择动作类型
  2. 系统异步提取骨架序列并分类动作
  3. 规则引擎评分，输出关键指标与缺陷列表
  4. LLM 自动生成教练点评
  5. 用户查看报告，与 AI 教练对话追问
```

📸 **[建议插图：用例图 Use Case Diagram]**

---

## Slide 4｜系统架构：分层架构

### 采用经典四层架构（Layered Architecture）

```
┌────────────────────────────────────────────────┐
│              表示层 Presentation Layer          │
│         React 18 + Vite + Tailwind CSS          │
│  Upload / Analyzing / Dashboard / AIChat 页面   │
└────────────────────────┬───────────────────────┘
                         │ HTTP / REST API
┌────────────────────────▼───────────────────────┐
│               接口层 Interface Layer            │
│                  FastAPI Router                 │
│    /upload  /status  /report  /chat  endpoints  │
└────────────────────────┬───────────────────────┘
                         │ 函数调用
┌────────────────────────▼───────────────────────┐
│              业务逻辑层 Business Layer           │
│  ┌───────────┐  ┌──────────────┐  ┌──────────┐ │
│  │ 姿态提取  │  │  规则评估引擎 │  │ LLM服务  │ │
│  │pose_svc   │  │  strategies  │  │llm_svc   │ │
│  └───────────┘  └──────────────┘  └──────────┘ │
└────────────────────────┬───────────────────────┘
                         │ 模型推理 / 数据读写
┌────────────────────────▼───────────────────────┐
│               数据层 Data Layer                 │
│  MediaPipe 模型 · ONNX 模型 · 视频文件存储      │
│  Pydantic 数据模型（FramePose / Point）         │
└────────────────────────────────────────────────┘
```

**分层优势**：各层职责单一，上层只依赖下层接口，便于独立测试与替换

📸 **[建议插图：分层架构图，或整体系统截图]**

---

## Slide 5｜技术栈总览

| 层级 | 技术选型 | 用途 |
|------|----------|------|
| **前端** | React 18 + Vite + Tailwind CSS | 组件化 UI |
| **后端** | FastAPI + Python 3.11 | 异步 REST API |
| **姿态估计** | MediaPipe PoseLandmarker (Lite) | 33关键点提取 |
| **动作分类** | ONNX Runtime (ST-GCN 架构) | 动作类型识别 |
| **图像处理** | OpenCV | 视频解帧 |
| **大语言模型** | 通义千问 qwen-turbo（OpenAI 兼容 API） | AI 教练对话 |
| **数据验证** | Pydantic v2 | 数据模型与类型约束 |
| **异步处理** | FastAPI Background Tasks | 视频处理并发 |

---

## Slide 6｜软件工程核心：设计模式应用

> 本项目在评估引擎中显式采用了**策略模式（Strategy Pattern）**

### 问题背景

- 系统需要支持 13 种不同健身动作，每种动作的评估逻辑完全不同
- 若用 `if/elif` 堆砌所有动作，代码将极难维护，且每次新增动作都要改动核心逻辑

### 策略模式结构（UML 类图）

```
          ┌──────────────────────────────┐
          │      <<Abstract>>            │
          │    BaseActionStrategy        │
          │──────────────────────────────│
          │ + evaluate(poses) → Tuple    │  ← 抽象方法（接口契约）
          └──────────────┬───────────────┘
                         │ 继承 (Inheritance)
          ┌──────────────┼───────────────────────────┐
          │              │                           │
  ┌───────▼──────┐ ┌─────▼──────────┐ ┌─────────────▼───┐
  │SquatStrategy │ │DeadliftStrategy│ │BenchPressStrategy│  ...共13个
  │──────────────│ │────────────────│ │─────────────────│
  │evaluate()    │ │evaluate()      │ │evaluate()       │
  └──────────────┘ └────────────────┘ └─────────────────┘
          ▲
          │ 运行时动态选择 (Context)
  ┌───────┴──────────────┐
  │   evaluate_action()  │  ← 根据 action_name 选择对应 Strategy
  └──────────────────────┘
```

```python
# 抽象基类：定义接口契约
class BaseActionStrategy(ABC):
    @abstractmethod
    def evaluate(self, poses: List[FramePose]) \
        -> Tuple[int, List[Dict], List[Dict]]:
        pass

# Context：根据动作名称动态选择策略
STRATEGY_MAP = {
    "深蹲": SquatStrategy,
    "硬拉": DeadliftStrategy,
    "卧推": BenchPressStrategy,
    # ... 13 种
}
strategy_cls = STRATEGY_MAP.get(action_name)
score, issues, metrics = strategy_cls().evaluate(poses)
```

---

## Slide 7｜SOLID 原则的体现

> 规则引擎的设计严格遵循 SOLID 中的三条核心原则

### S — 单一职责原则（Single Responsibility）

每个 Strategy 类只负责**一种动作**的评估逻辑，互不干扰：
- `SquatStrategy` 只懂深蹲
- `DeadliftStrategy` 只懂硬拉

### O — 开闭原则（Open/Closed Principle）

> **对扩展开放，对修改封闭**

新增一种动作（如"保加利亚深蹲"）：
- ✅ 只需新建一个 `BulgarianSquatStrategy(BaseActionStrategy)` 类
- ✅ 在 `STRATEGY_MAP` 中注册一行
- ❌ 无需修改任何已有 Strategy 或核心调用逻辑

### L — 里氏替换原则（Liskov Substitution）

所有 Strategy 子类都可以无缝替换 `BaseActionStrategy`，调用方 `evaluate_action()` 对具体类型无感知：

```python
# 调用方永远只看 BaseActionStrategy 的接口
strategy: BaseActionStrategy = strategy_cls()
score, issues, metrics = strategy.evaluate(poses)
# 无论 strategy 是 SquatStrategy 还是 DeadliftStrategy，行为一致
```

---

## Slide 8｜异步处理：生产者-消费者模型

> 视频文件通常较大，处理耗时 10–60 秒，不能阻塞 HTTP 请求

### 设计方案：异步任务 + 状态轮询

```
客户端                              服务器
  │                                   │
  │── POST /api/upload ─────────────▶ │
  │◀── { video_id } ─────────────── │  立即返回，启动后台任务
  │                                   │
  │── GET /status/{id} ────────────▶ │  ← 每2秒轮询
  │◀── { progress: 45% } ────────── │
  │                                   │
  │── GET /status/{id} ────────────▶ │
  │◀── { status: "completed" } ───── │
  │                                   │
  │── GET /report/{id} ────────────▶ │
  │◀── { score, metrics, ... } ───── │
```

```python
# FastAPI Background Tasks：请求立即返回，任务后台执行
@app.post("/api/upload")
async def upload_video(background_tasks: BackgroundTasks, ...):
    video_id = str(uuid.uuid4())
    processing_jobs[video_id] = {"status": "processing", "progress": 0}
    background_tasks.add_task(process_video_task, video_id, video_path)
    return {"video_id": video_id}   # 立即返回，不等处理完成
```

**软件工程意义**：将**长时间任务**与**请求响应周期**解耦，提升系统响应性

---

## Slide 9｜数据建模：Pydantic 数据模型

> 使用 Pydantic v2 进行**运行时数据验证**，确保层间数据契约

```python
class Point(BaseModel):
    x: float          # 归一化坐标 [0, 1]
    y: float
    z: float
    visibility: float # 置信度 [0, 1]

class FramePose(BaseModel):
    timestamp: float              # 帧时间戳（秒）
    keypoints: Dict[str, Point]   # 关键点名称 → 坐标

class VideoAnalysisResult(BaseModel):
    score: int
    issues: List[Dict[str, Any]]
    metrics: List[Dict[str, Any]]
    detected_action: str
    initial_assessment: str
```

**软件工程意义**：
- **类型安全**：字段类型错误在数据进入业务层前被拦截
- **自文档化**：数据结构即文档，FastAPI 自动生成 OpenAPI Spec
- **单一数据来源**：前端、后端、LLM Prompt 共享同一份 metrics schema

---

## Slide 10｜模块一：姿态提取与信号处理

### MediaPipe PoseLandmarker

- 使用 **VIDEO 模式**（逐帧时序推理，精度优于逐帧 IMAGE 模式）
- 提取 33 个人体关键点，过滤面部节点，保留躯干四肢 22 个关键点
- 每个关键点输出 `(x, y, z, visibility)` 归一化坐标

### 关键优化：EMA 时序平滑（信号处理思想）

> **问题**：MediaPipe 单帧检测存在噪声，关键点坐标在相邻帧间随机波动（抖动）
> **解决**：指数移动平均（Exponential Moving Average）+ 低置信度帧冻结

```python
_EMA_ALPHA = 0.4  # 当前帧权重 40%，历史帧权重 60%

def _apply_ema(smoothed, current, alpha):
    for name, pt in current.items():
        if pt.visibility < 0.5 and name in smoothed:
            result[name] = smoothed[name]       # 低置信度：冻结不更新
        elif name in smoothed:
            prev = smoothed[name]
            result[name] = Point(
                x=alpha * pt.x + (1-alpha) * prev.x,  # EMA 公式
                y=alpha * pt.y + (1-alpha) * prev.y,
                z=alpha * pt.z + (1-alpha) * prev.z,
            )
```

**α 参数的权衡**：α 越小 → 越平滑但响应越滞后；α 越大 → 响应越快但噪声越多

📸 **[建议插图：EMA 平滑前 vs 平滑后骨架对比截图]**

---

## Slide 11｜模块二：规则评估引擎

### 几何计算工具层（geometry_utils.py）

评估引擎的底层依赖，提供可复用的几何计算：

```python
def calculate_angle(p1: Point, p2: Point, p3: Point) -> float:
    """以 p2 为顶点，计算三点夹角（度）"""
    v1 = [p1.x - p2.x, p1.y - p2.y]
    v2 = [p3.x - p2.x, p3.y - p2.y]
    cos_angle = dot(v1, v2) / (|v1| * |v2|)
    return degrees(acos(clamp(cos_angle, -1, 1)))
```

### 深蹲评估逻辑示例

```python
class SquatStrategy(BaseActionStrategy):
    def evaluate(self, poses):
        # 步骤1：找关键帧（最深点）
        deepest_frame = max(poses, key=lambda f: f.keypoints["left_hip"].y)

        # 步骤2：量化指标
        hip_below_knee = hip.y >= knee.y
        leg_angle = calculate_angle(hip, knee, ankle)

        # 步骤3：规则判断 → 扣分 + 记录
        if not hip_below_knee:
            score -= 15
            issues.append({"severity": "medium", "issue": "下蹲深度不足..."})

        # 步骤4：输出结构化 metrics（供前端展示 + LLM 引用）
        metrics.append({"label":"髋部深度", "value":"低于膝盖",
                        "ideal":"低于膝盖", "status":"达标"})
```

**关键设计**：evaluate() 同时输出给**人类看的**（前端卡片）和给 **LLM 看的**（prompt 上下文）的数据

📸 **[建议插图：关键指标卡片截图，绿/橙色编码]**

---

## Slide 12｜模块三：规则引擎 + LLM 联合评估

### 核心设计思想

```
              规则引擎                      LLM
          （精确，可量化）           （自然语言，个性化）
               │                           │
         找到问题是什么              解释为什么 + 怎么改
         output: metrics            input: metrics
               └─────────────────────────→┘
                    结构化指标作为桥梁
```

> **为什么不直接把原始骨架坐标发给 LLM？**
> 一段 30 秒视频有约 900 帧 × 22 个关键点 × 4 个数值 = **79,200 个数字**
> LLM 无法从中提取有意义的运动模式，且严重超出 token 限制

### Prompt 工程设计

```
以下是用户刚完成的 [深蹲] 分析报告：

综合评分：75/100
关键指标：
  - 最低点膝盖角度: 87°（理想: ≥50°，状态: 正常）
  - 髋部深度: 低于膝盖（理想: 低于膝盖，状态: 达标）
  - 躯干前倾角: 152°（理想: >160°，状态: 偏差）

检测到的问题：
  - 第2.3s：躯干前倾过多，角度152°（严重程度: medium）

请用2~4句话给出AI教练点评：引用具体数值，最后给出鼓励语
```

📸 **[建议插图：AI 教练点评 + 聊天界面截图]**

---

## Slide 13｜前端：组件化设计

### React 组件树（Component Tree）

```
App
└── 路由状态机（upload → analyzing → dashboard）
    ├── UploadVideo        — 文件上传 + 动作选择
    ├── Analyzing          — 进度条 + 轮询 /status
    └── Dashboard          — 报告主页面
        ├── VideoPlayer    — 视频 + 骨架叠加画布
        ├── MetricCard     — 单条指标（绿/橙色编码）
        ├── IssueList      — 缺陷列表（点击跳转时间轴）
        └── AICoachChat    — 多轮对话组件
```

### 骨架渲染：帧间线性插值

> **问题**：后端按帧率提取数据（~30fps），`requestAnimationFrame` 以 60fps 渲染，直接取最近帧会导致骨架在视频播放时"跳跃"

```javascript
// 找前后两帧，按播放时间线性插值
const t = (currentTime - frameA.timestamp)
        / (frameB.timestamp - frameA.timestamp);  // t ∈ [0, 1]

interpolatedKeypoints[name] = {
    x: kpA[name].x + (kpB[name].x - kpA[name].x) * t,
    y: kpA[name].y + (kpB[name].y - kpA[name].y) * t,
};
```

**软件工程意义**：视图层自行处理渲染平滑，**不污染数据层**的存储格式

📸 **[建议插图：Dashboard 完整截图，包含视频+骨架+指标+对话]**

---

## Slide 14｜接口设计：RESTful API

### API 端点设计

| Method | Endpoint | 职责 | 返回 |
|--------|----------|------|------|
| `POST` | `/api/upload` | 接收视频，启动后台任务 | `{ video_id }` |
| `GET` | `/api/process/status/{id}` | 查询处理进度 | `{ status, progress }` |
| `GET` | `/api/video/{id}/report` | 获取完整报告 | `{ score, metrics, issues, ... }` |
| `POST` | `/api/video/{id}/chat` | AI 教练对话 | `{ reply }` |

### 接口设计原则

- **无状态（Stateless）**：每个请求携带完整信息，服务端不依赖 Session
- **资源导向**：以 `video_id` 为资源标识符贯穿全流程
- **关注点分离**：上传、处理状态、报告读取、对话 分为四个独立端点

```python
# FastAPI 自动生成 OpenAPI / Swagger 文档
# 访问 http://localhost:8000/docs 即可查看全部接口
```

📸 **[建议插图：Swagger UI 接口文档截图]**

---

## Slide 15｜技术难点与解决方案

| 难点 | 软件工程视角 | 解决方案 |
|------|-------------|----------|
| **关键点抖动** | 信号质量问题影响上层业务逻辑 | EMA 时序平滑在数据层消化，业务层无感知 |
| **13种动作扩展** | 开闭原则：新增不应修改现有代码 | Strategy 模式 + STRATEGY_MAP 注册表 |
| **LLM 上下文过长** | Token 限制 & 信噪比问题 | 规则引擎提炼结构化 metrics，而非原始坐标 |
| **长任务阻塞** | 同步处理无法满足响应性需求 | 异步 Background Task + 状态轮询解耦 |
| **骨架渲染跳帧** | 数据采样率 ≠ 渲染帧率 | 前端帧间线性插值，表示层自行补帧 |
| **Rep 计数** | 无依赖的信号处理需求 | 均值过零点法，O(n) 时间复杂度 |

---

## Slide 16｜当前进度总结

### 已完成 ✅

- [x] 需求分析与系统架构设计（分层架构）
- [x] Pydantic 数据模型定义（类型安全契约）
- [x] MediaPipe 骨架提取 + EMA 平滑
- [x] Strategy 模式评估引擎（13 种动作）
- [x] 结构化 Metrics 输出（规则引擎 × LLM 联合）
- [x] 动作次数自动估算（均值过零点法）
- [x] RESTful API 设计（上传 / 状态 / 报告 / 对话）
- [x] 异步任务处理（Background Tasks + 轮询）
- [x] React 组件化前端（含帧间插值骨架渲染）
- [x] LLM 集成（初始点评 + 多轮对话）

### 待完成 🔄

- [ ] ONNX 动作分类模型训练与部署
- [ ] 用户账户系统（历史数据持久化）
- [ ] 移动端响应式适配
- [ ] 单元测试覆盖（Strategy / geometry_utils）

---

## Slide 17｜后续计划

### 短期（2周内）

1. **ONNX 动作分类**：ST-GCN 架构训练，输入 `[N, C, T, V, M]` 骨架张量，替代当前启发式降级
2. **测试覆盖**：为 `geometry_utils` 和各 Strategy 补充单元测试，保证重构安全

### 中期（1个月）

3. **数据持久化**：引入数据库（SQLite / PostgreSQL），存储用户历史评估，支持进步曲线展示
4. **实时摄像头模式**：WebRTC 推流 + 后端 STREAM 模式，边做边评估

### 长期探索

5. **多模态增强**：结合音频（喘息声、器械碰撞声）判断疲劳与负重
6. **个性化训练计划**：LLM 根据历史评估数据生成周期训练方案

---

## Slide 18｜致谢 & Q&A

**感谢聆听！**

> **后端**：FastAPI · MediaPipe · ONNX · Python 3.11
> **前端**：React 18 · Vite · Tailwind CSS
> **AI**：通义千问 qwen-turbo（阿里云 DashScope）
> **核心设计模式**：策略模式 · 分层架构 · RESTful API · 异步任务

---

## 附录 A｜类图：策略模式完整结构

```
<<abstract>>
BaseActionStrategy
─────────────────────
+ evaluate(poses: List[FramePose])
  → (score: int, issues: List[Dict], metrics: List[Dict])

    ├── SquatStrategy         深蹲
    ├── DeadliftStrategy      硬拉
    ├── BenchPressStrategy    卧推
    ├── PushUpStrategy        俯卧撑
    ├── PullUpStrategy        引体向上
    ├── RowStrategy           坐姿划船
    ├── LatPulldownStrategy   高位下拉
    ├── OverheadPressStrategy 肩上推举
    ├── LateralRaiseStrategy  侧平举
    ├── BicepCurlStrategy     哑铃弯举
    ├── LungeStrategy         弓步蹲
    ├── CrunchStrategy        仰卧起坐
    └── HangingLegRaiseStrategy 悬垂举腿
```

## 附录 B｜序列图：视频处理完整流程

```
用户        前端           后端API        姿态服务       LLM服务
 │           │               │               │               │
 │─上传视频→ │               │               │               │
 │           │─POST /upload→ │               │               │
 │           │               │─启动后台任务──→│               │
 │           │◀─{video_id}── │               │               │
 │           │               │               │ 提取骨架帧...  │
 │           │─轮询 /status→ │               │               │
 │           │◀─{progress}── │               │               │
 │           │               │               │─骨架完成──────→│
 │           │               │               │               │ 生成初始点评
 │           │               │◀─────────────────────────────── │
 │           │─GET /report──→│               │               │
 │           │◀─{完整报告}── │               │               │
 │◀─展示报告─│               │               │               │
```

## 附录 C｜评分规则速查（深蹲）

| 检测项 | 检测方法 | 扣分 | 严重程度 |
|--------|----------|------|----------|
| 髋部深度 | `hip.y >= knee.y` | -15 分 | medium |
| 膝盖角度 | `angle(hip,knee,ankle) < 50°` | -10 分 | medium |
| 躯干前倾 | `angle(shoulder,hip,knee) < 160°` | -20 分 | high |
