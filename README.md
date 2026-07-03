# Smart Gym 运行说明

## 1. 安装 Node.js

安装 Node.js 22 LTS：

<https://nodejs.org/>

检查：

```bash
node -v
npm -v
```

## 2. 安装 uv

macOS / Linux：

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

如果 macOS 已安装 Homebrew，也可以：

```bash
brew install uv
```

Windows PowerShell：

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

检查：

```bash
uv --version
```

## 3. 启动后端

```bash
cd backend
uv sync
uv run uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

后端地址：

```text
http://127.0.0.1:8000
```

`backend/.env` 已包含 API 配置。如需换 Key，直接改这个文件后重启后端。

## 4. 启动前端

新开一个终端：

```bash
cd frontend
npm install
npm run dev
```

浏览器打开：

```text
http://localhost:5173
```

前端会通过 Vite 代理访问后端 `http://localhost:8000`。
