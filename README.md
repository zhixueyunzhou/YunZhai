# YunZhai

云斋：本地模型上传到 RustFS（S3 兼容对象存储），并使用 MongoDB 管理模型元数据。

## 本地运行

1. 复制环境变量模板并填写 MongoDB、RustFS 配置：

   ```bash
   cp .env.example .env
   ```

2. 安装依赖：

   ```bash
   uv sync
   cd ui && npm install && npm run build && cd ..
   ```

3. 启动服务：

   ```bash
   uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

4. 打开 `http://localhost:8000`。首次启动时会自动确认并创建 `S3_BUCKET` 指定的存储桶。

前端开发时也可以运行 `cd ui && npm run dev`，Vite 会把 `/api` 代理到 `http://127.0.0.1:8000`。

## 前端页面

| 路由 | 页面 | 说明 |
| --- | --- | --- |
| `/` | 工作台 | 模型、文件、存储和任务概览 |
| `/models` | 模型仓库 | 模型列表、筛选与本地文件夹上传 |
| `/storage` | 存储管理 | RustFS 连接、存储桶与对象布局 |
| `/tasks` | 上传任务 | 上传结果与任务进度 |
| `/access` | 访问凭证 | 后续凭证与 Token 管理入口 |
| `/settings` | 系统设置 | 当前运行配置与后续设置入口 |

前端源码按职责拆分：

- `ui/src/views/`：独立路由页面
- `ui/src/components/`：布局与可复用组件
- `ui/src/composables/useYunzhai.ts`：跨页面共享的模型与上传状态
- `ui/src/api/`：后端接口与上传请求
- `ui/src/types/`：接口和业务类型
- `ui/src/utils/`：格式化与通用工具
