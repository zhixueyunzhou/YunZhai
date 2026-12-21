# yunzhai

云斋（YunZhai）模型仓库命令行工具，用于上传、下载和管理云斋服务中的本地模型。

本包只包含 CLI 客户端，不包含云斋服务端和 Web 页面。使用前需要有一个可访问的云斋服务。

## 安装

需要 Python 3.12 或更高版本：

```bash
python -m pip install yunzhai
```

安装完成后检查版本：

```bash
yunzhai --version
```

## 快速开始

将本地模型目录上传到云斋：

```bash
yunzhai upload ./Qwen/Qwen3.5-0.8B --endpoint http://192.168.31.241:8000
```

也可以显式指定仓库 ID：

```bash
yunzhai upload ./local-model --repo-id Qwen/Qwen3.5-0.8B
```

仓库 ID 使用“命名空间/仓库名”格式，全局唯一且不区分大小写。反斜杠会自动规范为
`/`。未指定 `--repo-id` 时，默认取上传路径的最后两级；例如
`./Qwen/Qwen3.5-0.8B` 会登记为 `Qwen/Qwen3.5-0.8B`。

查看模型列表和详情：

```bash
yunzhai list --endpoint http://192.168.31.241:8000
yunzhai info Qwen/Qwen3.5-0.8B --endpoint http://192.168.31.241:8000
```

下载模型到本地目录：

```bash
yunzhai download Qwen/Qwen3.5-0.8B ./Qwen/Qwen3.5-0.8B --endpoint http://192.168.31.241:8000
```

下载和查看详情直接使用唯一的仓库 ID，不需要内部随机 ID。

## 命令

| 命令 | 别名 | 说明 |
| --- | --- | --- |
| `yunzhai upload FOLDER` | `push` | 递归上传本地模型目录，大文件分片直传 RustFS，支持 `--repo-id` 和 `--no-progress` |
| `yunzhai download MODEL [DESTINATION]` | `pull` | 下载模型，保留目录结构并支持断点续传 |
| `yunzhai list` | `ls` | 列出模型，支持 `--search`、`--status`、`--json` |
| `yunzhai info MODEL` | | 查看模型详情和文件列表 |
| `yunzhai status` | | 检查云斋服务的 MongoDB 与 RustFS 状态 |
| `yunzhai version` | | 显示 CLI 版本 |

使用 `yunzhai <command> --help` 查看各命令的全部参数。

## 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `YUNZHAI_ENDPOINT` | `http://127.0.0.1:8000` | 云斋服务地址 |
| `YUNZHAI_TOKEN` | | 可选的 Bearer Token |
| `YUNZHAI_TIMEOUT` | `300` | 请求超时时间，单位为秒 |
| `YUNZHAI_UPLOAD_CONCURRENCY` | `4` | 大文件分片上传并发数，范围 1～16 |

设置服务地址后，可以省略每个命令中的 `--endpoint`：

```bash
export YUNZHAI_ENDPOINT=http://192.168.31.241:8000
yunzhai list
```

## 下载行为

下载时会保留模型内部的相对目录。传输中断后，再次执行相同命令会从 `.part`
临时文件继续下载，完成后自动重命名为目标文件。

## 上传行为

上传前 CLI 会向云斋 API 申请预签名地址，然后直接连接 RustFS：

- 64 MB 以内的文件使用预签名单次 PUT。
- 更大的文件按 64 MB 分片并发上传，默认并发数为 4，可通过
  `YUNZHAI_UPLOAD_CONCURRENCY` 调整。
- 单个分片遇到超时或网络异常时自动退避重试，最多尝试 4 次。
- API 在收到全部分片后完成 multipart upload、校验最终大小并登记文件元数据。
- 如果同名仓库上一次上传失败，重新执行上传会先清理失败记录和 RustFS 中的残留文件，再重新创建仓库。

进度条统计的是 CLI 直接写入 RustFS 的字节数。执行上传的电脑需要能够直接访问
服务端 `S3_ENDPOINT_URL` 对应的 RustFS 地址；该地址只在预签名时使用，不会暴露
S3 密钥。

## 项目地址

- 源码仓库：<https://github.com/zhixueyunzhou/YunZhai>
- 问题反馈：<https://github.com/zhixueyunzhou/YunZhai/issues>

## 许可证

本项目使用 [Apache License 2.0](https://github.com/zhixueyunzhou/YunZhai/blob/main/yunzhai/LICENSE)。
