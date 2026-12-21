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
