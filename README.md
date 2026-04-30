# Smart Gym 🏋️‍♂️ - 智能动作评估系统部署指南

欢迎使用 Smart Gym！本指南将帮助您在**全新的电脑（无需预装复杂环境，仅需 Node.js 和 uv）**上，快速、完整地运行这套智能视频动作评估与 AI 辅导系统。

---

## 💻 1. 系统要求 (Prerequisites)

在开始部署前，请确保这台新电脑上已安装以下基础运行环境：
- **Node.js**（推荐 v22 LTS；最低需满足 Vite 要求：`^20.19.0 || >=22.12.0`）-> [下载地址](https://nodejs.org/)
- **uv**（用于管理后端 Python 3.11 环境）-> [安装指南](https://docs.astral.sh/uv/)

---

## 🧠 2. 部署后端引擎 (Backend: FastAPI + MediaPipe)

后端负责视频动作帧的实时提取、基于几何引擎的打分、以及桥接大模型（通义千问）进行报告解析。
分析任务与报告会默认持久化到 `backend/data/smart_gym.sqlite3`，该数据库为本地运行产物，不纳入 git。

### 步骤 2.1: 初始化 Python 依赖环境
打开终端并进入 `backend` 目录，用 `uv` 创建并同步后端依赖：
```bash
cd backend

# 根据 .python-version 使用 Python 3.11，并安装 pyproject.toml 中的依赖
uv sync
```

> 注：`uv` 会自动创建 `backend/.venv`，无需再手动 `source venv/bin/activate`。旧的 `backend/venv` 是历史 conda 环境，不再作为推荐启动方式。

### 步骤 2.2: 配置环境变量 (API Keys)
系统需要在后端目录读取通义千问大模型的 API 密钥。在 `backend` 根目录下，新建一个隐藏文件命名为 `.env`。
然后用文本编辑器在里面写入您的配置（当前使用的是 yunwu.ai 第三方代理和通义千问模型）：
```env
# backend/.env 例子
QWEN_API_KEY=sk-XXXXXXXXXXXXXXX  # 替换成您的真实 API Key
QWEN_BASE_URL=https://yunwu.ai/v1
```

### 步骤 2.3: 启动后端大引擎
一切就绪，用 uvicorn 拉起后端服务引擎：
```bash
uv run uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
看到终端输出 `Application startup complete` 且没有亮红灯报错，即证明后端已在 `http://127.0.0.1:8000` 完美挂载！

可以用健康检查接口确认后端连通：
```bash
curl http://127.0.0.1:8000/api/health
```

---

## 🎨 3. 部署前端体验 (Frontend: React + Tailwind)

前端部分负责暗色主题交互界面、上传与分析进度展示、Canvas 骨架叠加播放，以及 AI 教练对话面板。
顶部导航提供“上传”和“历史”入口。前端会在本地浏览器生成匿名 `client_id`，历史页会读取该浏览器对应的分析任务，并展示平均分、最佳成绩、最近变化和动作分布。历史页支持删除单条记录或清空当前浏览器的本地历史，删除时会同步移除对应的本地上传视频文件。

### 步骤 3.1: 恢复所有 Node.js 依赖
新开一个终端窗口（让后端那个终端保持运行），进入 `frontend` 目录：
```bash
cd frontend

# 一键根据现有的 package-lock.json 下载好所有 React / Tailwind / DOMPurify 包
npm install
```

### 步骤 3.2: 启动前端热更新服务器
```bash
npm run dev
```

成功启动后，终端会打印出一个地址，例如 `http://localhost:5173/`。
前端右上角会显示后端状态；如果显示“后端离线”，优先检查后端终端是否仍在运行，以及 Vite 代理是否正在转发 `/api` 请求。

---

## 🎯 4. 最终联调运行 (Enjoy!)

打开浏览器，访问前端服务器地址：[http://localhost:5173](http://localhost:5173)

1. 上传一段训练视频，并选择对应动作类型（系统当前聚焦深蹲、硬拉、卧推、俯卧撑、引体向上、二头弯举 6 种动作）。
2. 等待系统完成骨架提取、动作评估和 100 分制评分。
3. 打开报告页中的 AI 教练面板，继续追问动作问题，例如：*“我下次应该优先改哪里？”*
4. 返回顶部导航的 **历史** 页面，可以重新打开已完成的历史报告。

---
## 💡 维护常见 Q&A
**Q: 如何运行后端单元测试？**
A: 进入 `backend` 后运行 `uv run pytest`。当前测试覆盖几何工具、SQLite 存储层、匿名历史过滤、上传校验和 6 个核心动作评估策略。

**Q: 如何批量评测一批本地视频？**
A: 先参考 `docs/EVALUATION.md` 和 `data/evaluation/manifest.example.json` 创建本地 `data/evaluation/manifest.json`，再进入 `backend` 运行：
```bash
uv run python ../scripts/evaluate_dataset.py --manifest ../data/evaluation/manifest.json
```
只检查清单格式时可以运行：
```bash
uv run python ../scripts/evaluate_dataset.py --manifest ../data/evaluation/manifest.example.json --dry-run
```

**Q: 如果报错 `504 Outdated Optimize Dep` 导致浏览器白屏？**
A: 这是 Vite 的本地缓存过期导致。进入 `frontend`，**先关闭当前的 `npm run dev`**。运行 `rm -rf node_modules/.vite` 强删缓存包，然后再运行 `npm run dev -- --force`，即可满血复活。

**Q: 为什么上传视频后，立刻变成“报告不存在 404” 或 “分析进度卡在0%”？**
A: 当前任务状态已写入 SQLite。若仍出现该问题，优先检查后端是否正在运行、视频是否分析失败，以及 `backend/data/smart_gym.sqlite3` 是否可写。

**Q: 如何确认前后端联调是否正常？**
A: 后端运行时访问 `http://127.0.0.1:8000/api/health` 应返回 `{"status":"ok",...}`。前端页面右上角也会显示后端在线状态，点击该状态可以手动重试检查。
