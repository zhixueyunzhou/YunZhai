# YunZhai 云斋

**一方云斋，尽藏万象模型。**

云斋（YunZhai）是一个可私有化部署的模型与数据库仓库。它把本地模型目录和数据库备份保存在 RustFS（S3 兼容对象存储）中，使用 MongoDB 管理仓库元数据，并通过 Web 页面提供检索、统计、存储浏览和系统管理能力。

网页端负责查看、检索与管理，实际文件上传和下载由 `yunzhai` 命令行工具完成。CLI 通过服务端签发的预签名地址直接连接 RustFS，大文件支持分片并发上传和断点续传，文件不经过 API 服务器中转。

[![License](https://img.shields.io/badge/License-Apache--2.0-2f855a.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Vue](https://img.shields.io/badge/Vue-3-42b883?logo=vuedotjs&logoColor=white)](ui/package.json)
[![GitHub](https://img.shields.io/badge/GitHub-zhixueyunzhou%2FYunZhai-181717?logo=github)](https://github.com/zhixueyunzhou/YunZhai)

## 目录

- [平台效果图](#平台效果图)
- [核心特性](#核心特性)
- [系统架构](#系统架构)
- [快速开始](#快速开始)
- [命令行工具](#命令行工具)
- [Docker 部署](#docker-部署)
- [前端页面](#前端页面)
- [项目结构](#项目结构)
- [开发与测试](#开发与测试)
- [参与贡献](#参与贡献)
- [开源协议](#开源协议)

## 平台效果图

<p align="center">
  <img src="screenshots/1.png" alt="YunZhai 首页" width="100%">
  <br>
  <sub>YunZhai 首页</sub>
</p>

<table>
  <tr>
    <td width="50%" align="center">
      <img src="screenshots/2.png" alt="存储情况看板"><br>
      <sub>存储情况看板</sub>
    </td>
    <td width="50%" align="center">
      <img src="screenshots/3.png" alt="模型仓库"><br>
      <sub>模型仓库</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="screenshots/4.png" alt="模型详情"><br>
      <sub>模型详情</sub>
    </td>
    <td align="center">
      <img src="screenshots/5.png" alt="数据仓库"><br>
      <sub>数据仓库</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="screenshots/6.png" alt="上传模型指引"><br>
      <sub>上传模型指引</sub>
    </td>
    <td align="center">
      <img src="screenshots/7.png" alt="存储管理"><br>
      <sub>存储管理</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <img src="screenshots/8.png" alt="上传任务"><br>
      <sub>上传任务</sub>
    </td>
    <td align="center">
      <img src="screenshots/9.png" alt="系统设置"><br>
      <sub>系统设置</sub>
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <img src="screenshots/10.png" alt="关于云斋"><br>
      <sub>关于云斋</sub>
    </td>
  </tr>
</table>

## 核心特性

- **模型仓库**：使用“命名空间/仓库名”管理本地模型，可按任务、架构、参数规模、量化精度等维度筛选，并查看 README、模型卡片、文件清单和下载命令。
- **数据仓库**：保存整个数据库备份目录或单个数据库备份文件，支持检索、详情预览和与模型一致的上传、下载管理流程。
- **直传对象存储**：CLI 向 FastAPI 申请预签名地址后直接写入 RustFS，不占用 API 服务器磁盘；64 MB 以内的文件使用单次 PUT，更大的文件按 64 MB 分片并发上传。
- **可靠传输**：上传分片遇到超时或网络抖动会自动重试；下载中断后会从 `.part` 临时文件继续，完成后自动重命名。
- **可视化看板**：展示模型规模、存储占用、上传趋势、仓库状态和标签分布等统计信息。
- **存储与任务管理**：浏览 RustFS 桶内对象布局，查看仓库对象目录和最近 CLI 上传任务状态。
- **在线配置**：可在页面中修改 MongoDB、RustFS、对外访问地址和 CORS 配置，保存前会验证连接，重启服务后生效。
- **私有化部署**：适合在局域网或自有服务器中集中管理模型与数据库备份，不依赖第三方模型托管平台。

## 系统架构

```mermaid
flowchart LR
  browser["浏览器 / Web UI"] -->|REST API| api["FastAPI 服务"]
  cli["yunzhai CLI"] -->|创建仓库、申请预签名地址| api
  api --> mongo[("MongoDB")]
  api -->|检查、校验与清理对象| rustfs[("RustFS / S3 对象存储")]
  cli -->|分片直传或断点下载| rustfs
```

对象在 RustFS 中按仓库类型隔离存放：

```text
models/<model_id>/
databases/<database_id>/
```

MongoDB 保存仓库 ID、文件数量、大小、README、标签、上传状态等元数据。仓库 ID 全局唯一且不区分大小写，采用 `命名空间/仓库名` 格式，例如 `Qwen/Qwen3.5-0.8B` 或 `mysql/prod-backup`。

## 快速开始

### 环境要求

- Python 3.12 或更高版本
- [uv](https://docs.astral.sh/uv/)
- Node.js `^22.18.0` 或 `>=24.12.0`
- MongoDB
- RustFS 或其他兼容 S3 的对象存储服务

直接使用 Docker 部署时，宿主机无需安装 Python 和 Node.js。

### 本地运行

1. 克隆代码并复制环境变量模板：

   ```bash
   git clone https://github.com/zhixueyunzhou/YunZhai.git
   cd YunZhai
   cp .env.example .env
   ```

2. 编辑 `.env`，至少填写以下配置：

   | 变量 | 说明 |
   | --- | --- |
   | `S3_ENDPOINT_URL` | RustFS 地址，必须能被运行 CLI 的客户端直接访问 |
   | `S3_ACCESS_KEY` | RustFS Access Key |
   | `S3_SECRET_KEY` | RustFS Secret Key |
   | `S3_BUCKET` | 保存模型和数据库对象的存储桶，首次启动时不存在会自动创建 |
   | `MONGO_URI` | MongoDB 连接地址 |
   | `MONGO_DB` | MongoDB 数据库名称，默认 `yunzhai` |

3. 安装依赖并构建前端：

   ```bash
   uv sync
   cd ui && npm install && npm run build && cd ..
   ```

4. 启动服务：

   ```bash
   uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

5. 打开 <http://localhost:8000>。

前端开发时运行 `cd ui && npm run dev`，Vite 会把 `/api` 代理到 `http://127.0.0.1:8000`。

## 命令行工具

`yunzhai` 是该项目的命令行客户端。PyPI 发布后可直接安装：

```bash
python -m pip install -U yunzhai
```

也可以直接从当前源码运行：

```bash
uv sync
uv run yunzhai --help
```

设置默认服务地址：

```bash
export YUNZHAI_ENDPOINT=http://192.168.1.100:8000
yunzhai status
```

### 常用命令

```bash
# 查看服务、MongoDB 与 RustFS 状态
yunzhai status

# 上传模型
yunzhai upload ./Qwen/Qwen3.5-0.8B --model Qwen/Qwen3.5-0.8B

# 下载模型
yunzhai download --model Qwen/Qwen3.5-0.8B --local_dir ./Qwen/Qwen3.5-0.8B

# 上传数据库备份目录或单个备份文件
yunzhai upload ./mysql/prod-backup --dataset mysql/prod-backup
yunzhai upload ./prod-backup.sql --dataset mysql/prod-backup

# 下载数据库备份
yunzhai download --dataset mysql/prod-backup --local_dir ./mysql/prod-backup

# 列出和查看仓库
yunzhai list --search Qwen/ --status ready
yunzhai info Qwen/Qwen3.5-0.8B
yunzhai list --type database
yunzhai info mysql/prod-backup --type database
```

### 命令一览

| 命令 | 别名 | 说明 |
| --- | --- | --- |
| `yunzhai upload FOLDER --model REPO` | `push` | 上传模型目录 |
| `yunzhai upload PATH --dataset REPO` | `push` | 上传数据库备份目录或单个备份文件，`--database` 为同义别名 |
| `yunzhai download --model REPO --local_dir DIR` | `pull` | 下载模型，支持断点续传 |
| `yunzhai download --dataset REPO --local_dir DIR` | `pull` | 下载数据库备份，支持断点续传 |
| `yunzhai list` | `ls` | 列出模型或数据仓库，支持搜索、状态筛选和 JSON 输出 |
| `yunzhai info REPOSITORY` | | 查看模型或数据仓库详情和文件列表 |
| `yunzhai rename OLD NEW` | `mv` | 修改仓库 ID |
| `yunzhai status` | | 检查 API、MongoDB 和 RustFS 状态 |
| `yunzhai version` | | 显示 CLI 版本 |

上传和下载使用 `--model` / `--dataset` 明确区分仓库类型。未指定仓库 ID 时，CLI 默认取本地路径最后两级作为仓库 ID；例如 `./Qwen/Qwen3.5-0.8B` 会登记为 `Qwen/Qwen3.5-0.8B`。

`download` 统一使用 `--local_dir` 指定目标目录，同时兼容 `--local-dir` 和旧版位置参数写法。`list`、`info`、`rename` 通过 `--type model|database` 切换仓库类型，不传时默认操作模型仓库。

### 传输行为

- 不超过 64 MB 的文件使用预签名单次 PUT。
- 大于 64 MB 的文件按 64 MB 分片并发上传，默认并发数为 4，可通过 `YUNZHAI_UPLOAD_CONCURRENCY` 调整为 1～16。
- 单个分片遇到超时或网络异常会自动重试，最多尝试 4 次。
- 下载会保留仓库内部的相对目录；中断后再次执行相同命令，会从 `.part` 临时文件继续。
- 在交互式终端中会显示逐文件进度条，可追加 `--no-progress` 隐藏。
- 如果同名仓库上一次上传失败，重新执行上传时会先清理失败记录和 RustFS 残留文件，再重新创建；已完整存储或正在上传的同名仓库不会被自动覆盖。

预签名地址由服务端 `S3_ENDPOINT_URL` 生成，因此该地址必须能被运行 CLI 的电脑直接访问。执行上传的客户端无需持有 S3 密钥。

### CLI 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `YUNZHAI_ENDPOINT` | `http://127.0.0.1:8000` | 云斋服务地址 |
| `YUNZHAI_TIMEOUT` | `300` | API 请求超时时间，单位为秒 |
| `YUNZHAI_UPLOAD_CONCURRENCY` | `4` | 大文件分片上传并发数，范围 1～16 |

## Docker 部署

镜像会在构建阶段自动完成 Vue 前端构建，并打包 FastAPI 服务；运行环境只需要准备 MongoDB 和 RustFS。

1. 准备环境变量：

   ```bash
   cp .env.example .env
   ```

   编辑 `.env`。容器内的 `127.0.0.1` 指向容器自身，因此 MongoDB、RustFS 地址需要填写容器可访问的局域网 IP 或其他服务地址。`S3_ENDPOINT_URL` 还必须能被运行 `yunzhai upload` 的客户端直接访问；需要固定对外访问地址时，同时设置 `YUNZHAI_PUBLIC_ENDPOINT`。

2. 构建镜像：

   ```bash
   docker build -t yunzhai:latest .
   ```

   `Dockerfile` 中的基础镜像使用官方名称，会自动走 Docker daemon 已配置的 `registry-mirrors`；npm 使用 `registry.npmmirror.com`，Python 包使用清华 TUNA 源。如果宿主机尚未配置 Docker 镜像加速，可以在构建时直接指定基础镜像地址：

   ```bash
   docker build \
     --build-arg NODE_IMAGE=docker.1ms.run/library/node:22-alpine \
     --build-arg PYTHON_IMAGE=docker.1ms.run/library/python:3.12-slim \
     -t yunzhai:latest .
   ```

3. 启动容器：

   `.env` 中的配置值可能带引号，而 Docker 的 `--env-file` 不会自动去除引号。先在当前 shell 中加载配置，再通过 `-e` 传入容器：

   ```bash
   set -a
   source .env
   set +a

   docker run -d \
     --name yunzhai \
     --restart unless-stopped \
     -e S3_ENDPOINT_URL \
     -e S3_ACCESS_KEY \
     -e S3_SECRET_KEY \
     -e S3_BUCKET \
     -e S3_REGION \
     -e MONGO_URI \
     -e MONGO_DB \
     -e YUNZHAI_PUBLIC_ENDPOINT \
     -e CORS_ORIGINS \
     -p 8000:8000 \
     -v yunzhai-config:/config \
     yunzhai:latest
   ```

   打开 `http://localhost:8000`。首次启动时会自动确认并创建 `S3_BUCKET` 指定的存储桶。

镜像默认以非 root 用户运行，并内置基于 `/api/health` 的健康检查。上面的环境变量用于首次启动时传入配置；在页面“系统设置”中保存的配置会写入容器的 `/config/.env`，`-v yunzhai-config:/config` 可确保这些修改在容器重建后仍然保留。

查看运行状态和日志：

```bash
docker logs -f yunzhai
docker inspect --format '{{.State.Health.Status}}' yunzhai
```

代码更新后重新构建镜像，删除旧容器并使用相同参数重新启动：

```bash
docker rm -f yunzhai
docker build -t yunzhai:latest .

set -a
source .env
set +a

docker run -d \
  --name yunzhai \
  --restart unless-stopped \
  -e S3_ENDPOINT_URL \
  -e S3_ACCESS_KEY \
  -e S3_SECRET_KEY \
  -e S3_BUCKET \
  -e S3_REGION \
  -e MONGO_URI \
  -e MONGO_DB \
  -e YUNZHAI_PUBLIC_ENDPOINT \
  -e CORS_ORIGINS \
  -p 8000:8000 \
  -v yunzhai-config:/config \
  yunzhai:latest
```

> [!IMPORTANT]
> 当前版本未内置用户登录与权限控制，请仅在可信网络中使用。如需公网访问，请先在反向代理层增加 HTTPS、身份认证和访问控制。

## 前端页面

| 路由 | 页面 | 说明 |
| --- | --- | --- |
| `/` | 首页 | 全屏封面入口 |
| `/dashboard` | 存储情况 | 模型与数据仓库的容量、状态、上传趋势和存储分布看板 |
| `/models` | 模型仓库 | 按任务、架构、参数规模和量化精度等分类筛选模型 |
| `/models/:modelId` | 模型详情 | README 预览、仓库元信息、文件列表、下载命令与删除入口 |
| `/databases` | 数据仓库 | 按存储状态和命名空间筛选数据库仓库 |
| `/databases/:databaseId` | 数据库详情 | README、SQL/文本文件预览、文件清单、下载命令与删除入口 |
| `/upload` | 上传模型 / 数据库 | 根据当前访问地址生成 `yunzhai` 上传命令 |
| `/storage` | 存储管理 | 浏览 RustFS 连接状态、模型与数据仓库对象布局 |
| `/tasks` | 上传任务 | 查看模型与数据库的 CLI 上传结果和任务状态 |
| `/settings` | 系统设置 | 在线修改 `.env` 配置并重启服务 |
| `/about` | 关于云斋 | 项目定位、核心能力、上传流程与技术组成简介 |

服务端配置只保存在 `.env`。在 `/settings` 保存后会先验证新的 MongoDB 和 RustFS 连接，再更新 `.env`；点击“保存并重启”后服务会重新加载配置。

删除模型或数据库时，前端会强制等待 5 秒并要求再次输入完整仓库 ID；后端校验确认信息后，会同时清理 MongoDB 记录和 RustFS 中对应前缀下的全部对象。

## 项目结构

```text
.
├── app/                    # FastAPI 服务端
│   ├── api/                # API 路由、依赖注入与统一异常处理
│   ├── core/               # 环境配置、生命周期与领域异常
│   ├── repositories/       # MongoDB 数据访问
│   ├── schemas/            # Pydantic 请求与响应模型
│   ├── services/           # 模型、数据仓库、存储与配置业务逻辑
│   ├── storage/            # RustFS / S3 对象存储访问
│   └── utils/              # 文件路径、下载头和运行地址工具
├── ui/                     # Vue 3 + Vite + Tailwind CSS 前端
│   └── src/
│       ├── api/            # 后端接口封装
│       ├── components/     # 布局与可复用组件
│       ├── composables/    # 共享状态与交互逻辑
│       ├── router/         # 页面路由
│       ├── types/          # 接口和业务类型
│       └── views/          # 独立路由页面
├── yunzhai/                # 可发布到 PyPI 的 CLI 客户端
├── screenshots/            # README 平台效果图
├── test/                   # 服务端、CLI 与 API 测试
├── Dockerfile              # Web 与服务端一体化镜像
├── pyproject.toml          # Python 项目配置
└── .env.example            # 服务端环境变量模板
```

## 开发与测试

安装完整开发与服务端依赖：

```bash
uv sync
cd ui && npm install && cd ..
```

准备好 `.env` 后运行测试：

```bash
uv run pytest
```

检查并构建前端：

```bash
cd ui
npm run type-check
npm run build
```

同时开发后端和前端时，需要分别启动两个进程：

```bash
# 终端 1
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000

# 终端 2
cd ui && npm run dev
```

## 参与贡献

欢迎通过 [Issue](https://github.com/zhixueyunzhou/YunZhai/issues) 反馈问题或提交 Pull Request。

1. Fork 本仓库并从主分支创建功能分支。
2. 提交改动前确保后端测试和前端构建通过。
3. 不要提交真实 `.env`、访问密钥、数据库备份或任何敏感数据。
4. 在 Pull Request 中说明变更目的、实现方式和验证结果。

## 开源协议

本项目基于 [Apache License 2.0](LICENSE) 开源。

## 项目地址

- 源码仓库：<https://github.com/zhixueyunzhou/YunZhai>
- 问题反馈：<https://github.com/zhixueyunzhou/YunZhai/issues>
