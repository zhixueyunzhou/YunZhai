# yunzhai

[![PyPI](https://img.shields.io/pypi/v/yunzhai.svg)](https://pypi.org/project/yunzhai/)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://github.com/zhixueyunzhou/YunZhai)
[![License](https://img.shields.io/badge/License-Apache--2.0-2f855a.svg)](https://github.com/zhixueyunzhou/YunZhai/blob/main/LICENSE)

云斋（YunZhai）仓库命令行工具，用于上传、下载和管理云斋服务中的本地模型与数据仓库。

本包只包含 CLI 客户端，不包含云斋服务端和 Web 页面。使用前需要有一个可访问的云斋服务。
完整服务端、Web 页面和 Docker 部署说明请查看
[YunZhai 项目 README](https://github.com/zhixueyunzhou/YunZhai/blob/main/README.md)。

## 安装

需要 Python 3.12 或更高版本：

```bash
python -m pip install -U yunzhai
```

安装完成后检查版本：

```bash
yunzhai --version
```

### 从源码运行

```bash
git clone https://github.com/zhixueyunzhou/YunZhai.git
cd YunZhai
uv sync
uv run yunzhai --help
```

## 快速开始

先设置云斋服务地址：

```bash
export YUNZHAI_ENDPOINT=http://192.168.1.100:8000
yunzhai status
```

也可以在单个命令后追加 `--endpoint`，临时覆盖服务地址。

将本地模型目录上传到云斋：

```bash
# 未指定仓库 ID 时，默认取路径最后两级：Qwen/Qwen3.5-0.8B
yunzhai upload ./Qwen/Qwen3.5-0.8B

# 也可以显式指定仓库 ID
yunzhai upload ./local-model --model Qwen/Qwen3.5-0.8B
```

仓库 ID 使用“命名空间/仓库名”格式，全局唯一且不区分大小写。反斜杠会自动规范为
`/`。未指定 `--model` / `--dataset` 的仓库 ID 时，默认取上传路径的最后两级；例如
`./Qwen/Qwen3.5-0.8B` 会登记为 `Qwen/Qwen3.5-0.8B`。

查看模型列表和详情：

```bash
yunzhai list
yunzhai list --search Qwen/ --status ready
yunzhai info Qwen/Qwen3.5-0.8B
```

下载模型到本地目录：

```bash
yunzhai download --model Qwen/Qwen3.5-0.8B --local_dir ./Qwen/Qwen3.5-0.8B
```

省略 `--local_dir` 时，默认按照仓库 ID 创建相对保存目录，例如下载
`Qwen/Qwen3.5-0.8B` 会保存到 `./Qwen/Qwen3.5-0.8B`。

数据仓库使用同一套命令，通过 `--dataset` 与模型仓库分开（`--database` 是同义别名）：

```bash
yunzhai upload ./mysql/prod-backup --dataset mysql/prod-backup
yunzhai upload ./mysql/prod-backup.sql --dataset mysql/prod-backup
yunzhai list --type database
yunzhai info mysql/prod-backup --type database
yunzhai download --dataset mysql/prod-backup --local_dir ./mysql/prod-backup
```

`download` 与 `modelscope` 风格一致，使用 `--model` 或 `--dataset` 选择仓库类型，
并使用 `--local_dir`（兼容 `--local-dir` 和 `-o`）指定本地目录。旧版位置参数写法仍可继续使用，
但新脚本建议使用上述明确写法。数据仓库既支持上传整个备份目录，也支持直接上传单个 `.sql`、
`.dump` 或其他数据库备份文件。

`list`、`info`、`rename` 通过 `--type model|database` 切换仓库类型，不传时默认操作模型仓库。

## 命令

| 命令 | 别名 | 说明 |
| --- | --- | --- |
| `yunzhai upload FOLDER --model REPO` | `push` | 上传模型目录 |
| `yunzhai upload PATH --dataset REPO` | `push` | 上传数据仓库备份目录或单个备份文件，`--database` 为同义别名 |
| `yunzhai download --model REPO --local_dir DIR` | `pull` | 下载模型，支持断点续传 |
| `yunzhai download --dataset REPO --local_dir DIR` | `pull` | 下载数据仓库，支持断点续传 |
| `yunzhai list` | `ls` | 列出模型或数据仓库，支持 `--type`、`--search`、`--status`、`--json` |
| `yunzhai info REPOSITORY` | | 查看模型或数据仓库详情和文件列表，支持 `--type`、`--json` |
| `yunzhai rename OLD NEW` | `mv` | 修改模型或数据仓库的仓库 ID，支持 `--type` |
| `yunzhai status` | | 检查云斋 API、MongoDB 与 RustFS 状态，支持 `--json` |
| `yunzhai version` | | 显示 CLI 版本 |

未指定 `--model` / `--dataset` 时，上传也可以使用 `--repo-id` 指定仓库 ID；
`list --status` 支持 `uploading`、`ready`、`failed`。上传和下载都可以追加
`--no-progress` 隐藏进度条。

使用 `yunzhai <command> --help` 查看全部参数。

## 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `YUNZHAI_ENDPOINT` | `http://127.0.0.1:8000` | 云斋服务地址 |
| `YUNZHAI_TIMEOUT` | `300` | 请求超时时间，单位为秒 |
| `YUNZHAI_UPLOAD_CONCURRENCY` | `4` | 大文件分片上传并发数，范围 1～16 |

命令中的 `--endpoint` 优先级最高，其次是 `YUNZHAI_ENDPOINT`，最后才使用默认地址。
设置环境变量后，可以省略每个命令中的 `--endpoint`：

```bash
export YUNZHAI_ENDPOINT=http://192.168.1.100:8000
yunzhai list
```

## 下载行为

- 下载会保留仓库内部的相对目录。
- 未指定 `--local_dir` 时，默认使用仓库 ID 对应的相对目录。
- 目标文件已存在且大小一致时，CLI 会直接跳过，不重复下载。
- 传输中断后，再次执行相同命令会从 `.part` 临时文件继续下载，完成后自动重命名为目标文件。
- 在交互式终端中会显示逐文件进度条，可追加 `--no-progress` 隐藏。

## 上传行为

上传前 CLI 会向云斋 API 申请预签名地址，然后直接连接 RustFS：

- 64 MB 以内的文件使用预签名单次 PUT。
- 更大的文件按 64 MB 分片并发上传，默认并发数为 4，可通过
  `YUNZHAI_UPLOAD_CONCURRENCY` 调整。
- 单个分片遇到超时或网络异常时自动退避重试，最多尝试 4 次。
- API 在收到全部分片后完成 multipart upload、校验最终大小并登记文件元数据。
- 模型仓库写入 `models/<id>/`，数据仓库写入 `databases/<id>/`，类型之间互不影响。
- 如果同名仓库上一次上传失败，重新执行上传会先清理失败记录和 RustFS 中的残留文件，再重新创建仓库。
- 已存在且状态为 `ready` 或 `uploading` 的同名仓库不会被覆盖。
- 在交互式终端中会显示逐文件进度条，可追加 `--no-progress` 隐藏。

进度条统计的是 CLI 直接写入 RustFS 的字节数。执行上传的电脑需要能够直接访问
服务端 `S3_ENDPOINT_URL` 对应的 RustFS 地址；该地址只在预签名时使用，不会暴露
S3 密钥。

## 项目地址

- 源码仓库：<https://github.com/zhixueyunzhou/YunZhai>
- PyPI：<https://pypi.org/project/yunzhai/>
- 问题反馈：<https://github.com/zhixueyunzhou/YunZhai/issues>

## 许可证

本项目使用 [Apache License 2.0](https://github.com/zhixueyunzhou/YunZhai/blob/main/yunzhai/LICENSE)。
