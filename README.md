# YunZhai

云斋：把本地模型与数据库目录上传到 RustFS（S3 兼容对象存储），并使用 MongoDB 管理仓库元数据。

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

## CLI

浏览器端只读，用于查看模型和数据库信息并生成当前局域网地址对应的上传、下载命令；实际文件传输由 `yunzhai` CLI 完成。

本地安装后可直接使用：

```bash
yunzhai upload ./Qwen/Qwen3.5-0.8B --model Qwen/Qwen3.5-0.8B --endpoint http://192.168.31.241:8000
yunzhai download --model Qwen/Qwen3.5-0.8B --local_dir ./Qwen/Qwen3.5-0.8B --endpoint http://192.168.31.241:8000

yunzhai upload ./mysql/prod-backup --dataset mysql/prod-backup --endpoint http://192.168.31.241:8000
yunzhai download --dataset mysql/prod-backup --local_dir ./mysql/prod-backup --endpoint http://192.168.31.241:8000
```

常用命令：

```bash
yunzhai upload ./Qwen/Qwen3.5-0.8B --model Qwen/Qwen3.5-0.8B
yunzhai upload ./my-model --model my-namespace/my-model
yunzhai download --model Qwen/Qwen3.5-0.8B --local_dir ./Qwen/Qwen3.5-0.8B
yunzhai upload ./prod-backup.sql --dataset mysql/prod-backup
yunzhai download --dataset mysql/prod-backup --local_dir ./mysql/prod-backup
yunzhai list --search Qwen/ --status ready
yunzhai info Qwen/Qwen3.5-0.8B
yunzhai list --type database
yunzhai info mysql/prod-backup --type database
yunzhai status
```

`upload` 和 `download` 使用 `--model` / `--dataset` 明确区分模型仓库与数据仓库，
其中 `--dataset` 对应本项目的数据仓库（数据库）类型，也可写作 `--database`。
下载目录统一使用 `--local_dir`（兼容 `--local-dir`）。
`list`、`info` 和 `rename` 仍支持 `--type database`（等价写法 `--kind database`）；
不传时默认操作模型仓库。旧版位置参数下载与 `--repo-id` 上传写法继续兼容。
数据库类型既能上传整个备份目录，也能直接上传单个数据库备份文件。
数据库仓库与模型仓库使用相同的“命名空间/仓库名”规则，但数据分别保存在独立的
MongoDB 集合中；数据库对象存放在 RustFS 的 `databases/<database_id>/` 前缀下，
模型对象仍存放在 `models/<model_id>/` 前缀下。

仓库 ID 采用 Hugging Face 风格的“命名空间/仓库名”格式，例如
`Qwen/Qwen3.5-0.8B`。不需要单独维护组织；斜杠和反斜杠都会规范为 `/`。
仓库 ID 全局唯一，且不区分大小写。上传时如果没有指定 `--model` / `--dataset` 的仓库 ID，CLI 会取
本地路径的最后两级作为仓库 ID；下载时直接使用仓库 ID，不需要传内部随机 ID。

`upload` 有别名 `push`，`download` 有别名 `pull`，`list` 有别名 `ls`。下载会保留仓库内部的相对目录；中断后再次执行相同命令，会从 `.part` 临时文件断点续传。
在交互式终端中，上传和下载都会显示逐文件进度条；如需隐藏，可追加 `--no-progress`。
上传时 CLI 会向 API 申请预签名地址，然后直接写入 RustFS：不超过 64 MB 的文件使用单次 PUT，大文件使用 64 MB 分片并发上传，默认并发数为 4，可通过 `YUNZHAI_UPLOAD_CONCURRENCY` 调整。单个分片遇到超时或网络抖动会自动重试最多 4 次。因此进度条反映的是 CLI 到 RustFS 的真实传输进度，文件也不会先落到 API 服务器临时磁盘。

如果同名仓库上次上传失败，重新执行 `yunzhai upload` 时会自动清理失败记录及其 RustFS 文件后再重新创建；已完整存储或正在上传的同名仓库不会被自动覆盖。

预签名地址使用服务端 `.env` 中的 `S3_ENDPOINT_URL` 生成，因此该地址必须能被执行 `yunzhai upload` 的电脑直接访问。

也可以通过环境变量设置默认服务地址：

```bash
export YUNZHAI_ENDPOINT=http://192.168.31.241:8000
yunzhai list
```

## 前端页面

| 路由 | 页面 | 说明 |
| --- | --- | --- |
| `/` | 首页 | 全屏封面背景图 |
| `/dashboard` | 存储情况 | 模型与数据集的容量、状态、上传趋势和存储占用看板 |
| `/models` | 模型仓库 | 左侧按任务、架构、参数规模和量化等权重分面筛选，右侧以两栏卡片展示模型 |
| `/models/:modelId` | 模型详情 | README 预览、仓库元信息、文件列表、右侧下载命令与安全删除入口 |
| `/databases` | 数据仓库 | 与模型仓库一致的左侧分面筛选、右侧两栏卡片、搜索与分页列表 |
| `/databases/:databaseId` | 数据库详情 | README、SQL/文本文件预览、文件清单、下载命令与安全删除入口 |
| `/upload` | 上传模型 / 数据库 | 通过类型切换生成模型或数据库的 CLI 上传命令 |
| `/storage` | 存储管理 | RustFS 连接、模型与数据仓库对象布局 |
| `/tasks` | 上传任务 | 模型与数据库的 CLI 上传结果及任务状态 |
| `/settings` | 系统设置 | 在线修改服务端 `.env` 并重启服务 |
| `/about` | 关于云斋 | 项目定位、核心能力、上传流程与技术组成简介 |

服务端配置只保存在 `.env`。在 `/settings` 保存后会先验证新的 MongoDB 和 RustFS
连接，再更新 `.env`；点击“保存并重启”后服务会重新加载配置。

删除模型时，前端会强制等待 5 秒并要求再次输入完整仓库 ID；后端校验确认信息后，
会同时清理该模型的 MongoDB 记录和 RustFS 中 `models/<model_id>/` 前缀下的全部对象。
删除数据库时执行同样的二次确认，并清理数据库记录和 `databases/<database_id>/` 前缀下的对象。

项目结构按职责拆分：

- `app/main.py`：FastAPI 应用工厂、中间件与路由装配
- `app/api/`：API 路由、依赖注入与统一异常处理
- `app/schemas/`：请求和响应的 Pydantic 模型
- `app/services/`：模型/数据库、配置和系统重启业务编排
- `app/repositories/`：MongoDB 数据访问
- `app/storage/`：RustFS/S3 对象存储访问
- `app/core/`：环境配置、生命周期与领域异常
- `app/utils/`：文件路径、下载头和运行地址工具
- `ui/src/views/`：独立路由页面
- `ui/src/components/`：布局与可复用组件
- `ui/src/composables/useYunzhai.ts`：跨页面共享的模型、数据库与健康状态
- `ui/src/api/`：只读后端接口
- `ui/src/types/`：接口和业务类型
- `ui/src/utils/`：格式化与通用工具
- `yunzhai/`：可发布到 PyPI 的 CLI 客户端
- `test/`：CLI、客户端与后端下载接口测试
