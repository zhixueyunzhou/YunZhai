from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from tqdm import tqdm

from . import __version__
from .client import (
    DEFAULT_ENDPOINT,
    ModelDetails,
    ModelInfo,
    YunZhaiClient,
    YunZhaiError,
)
from .naming import normalize_repo_id, normalize_repo_reference


def _format_bytes(size: int) -> str:
    if size <= 0:
        return "0 B"
    units = ("B", "KB", "MB", "GB", "TB")
    exponent = 0
    while size >= 1024 ** (exponent + 1) and exponent < len(units) - 1:
        exponent += 1
    value = size / 1024**exponent
    digits = 0 if exponent == 0 or value >= 100 else 1 if value >= 10 else 2
    return f"{value:.{digits}f} {units[exponent]}"


def _shorten(value: str, limit: int = 28) -> str:
    if len(value) <= limit:
        return value
    return f"{value[: limit - 1]}…"


def _add_runtime_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--endpoint",
        dest="sub_endpoint",
        metavar="URL",
        help=f"云斋服务地址（默认 {DEFAULT_ENDPOINT}，也可通过 YUNZHAI_ENDPOINT 设置）",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yunzhai",
        description="云斋命令行工具：上传、下载和管理本地模型仓库。",
    )
    parser.add_argument(
        "--endpoint",
        metavar="URL",
        help=f"云斋服务地址（默认 {DEFAULT_ENDPOINT}）",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"yunzhai {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    upload = subparsers.add_parser(
        "upload",
        aliases=["push"],
        help="上传本地模型文件夹",
        description="选择本地模型文件夹，直接分片上传到 RustFS 私有仓。",
    )
    upload.add_argument("folder", type=Path, help="本地模型文件夹")
    upload.add_argument(
        "--repo-id",
        "--name",
        "-n",
        dest="name",
        help="仓库 ID（命名空间/仓库名）；默认取文件夹路径最后两级",
    )
    upload.add_argument(
        "--no-progress",
        action="store_true",
        help="隐藏上传进度条",
    )
    _add_runtime_options(upload)
    upload.set_defaults(handler=_run_upload, _parser=upload)

    download = subparsers.add_parser(
        "download",
        aliases=["pull"],
        help="下载模型到本地目录",
        description="按仓库 ID 下载模型的全部文件，支持中断续传。",
    )
    download.add_argument("model", help="仓库 ID（命名空间/仓库名）")
    download.add_argument(
        "destination",
        nargs="?",
        type=Path,
        help="本地保存目录，默认当前目录下的 <模型名称>",
    )
    download.add_argument(
        "--local-dir",
        "-o",
        type=Path,
        help="本地保存目录，等价于第二个位置参数",
    )
    download.add_argument(
        "--no-progress",
        action="store_true",
        help="隐藏下载进度条",
    )
    _add_runtime_options(download)
    download.set_defaults(handler=_run_download, _parser=download)

    list_models = subparsers.add_parser(
        "list",
        aliases=["ls"],
        help="列出模型仓库",
        description="列出云斋仓库中的模型。",
    )
    list_models.add_argument("--search", "-q", help="按仓库 ID 搜索")
    list_models.add_argument(
        "--status",
        choices=("uploading", "ready", "failed"),
        help="按状态筛选",
    )
    list_models.add_argument("--json", action="store_true", help="输出 JSON")
    _add_runtime_options(list_models)
    list_models.set_defaults(handler=_run_list)

    info = subparsers.add_parser(
        "info",
        help="查看模型详情",
        description="查看指定模型的元数据和文件列表。",
    )
    info.add_argument("model", help="仓库 ID（命名空间/仓库名）")
    info.add_argument("--json", action="store_true", help="输出 JSON")
    _add_runtime_options(info)
    info.set_defaults(handler=_run_info)

    rename = subparsers.add_parser(
        "rename",
        aliases=["mv"],
        help="修改仓库 ID",
        description="把已有仓库改为新的“命名空间/仓库名”格式 ID。",
    )
    rename.add_argument("model", help="当前仓库 ID")
    rename.add_argument("repo_id", help="新的仓库 ID，例如 Qwen/Qwen3.5-0.8B")
    _add_runtime_options(rename)
    rename.set_defaults(handler=_run_rename, _parser=rename)

    status = subparsers.add_parser(
        "status",
        help="检查服务状态",
        description="检查云斋 API、MongoDB 与 RustFS 连接状态。",
    )
    status.add_argument("--json", action="store_true", help="输出 JSON")
    _add_runtime_options(status)
    status.set_defaults(handler=_run_status)

    version = subparsers.add_parser("version", help="显示 CLI 版本")
    version.set_defaults(handler=_run_version)

    return parser


def _client_from_args(args: argparse.Namespace) -> YunZhaiClient:
    endpoint = getattr(args, "sub_endpoint", None) or getattr(args, "endpoint", None)
    return YunZhaiClient(endpoint=endpoint)


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _run_version(_: argparse.Namespace) -> int:
    print(f"yunzhai {__version__}")
    return 0


def _run_status(args: argparse.Namespace) -> int:
    with _client_from_args(args) as client:
        payload = client.status()

    if args.json:
        _print_json(payload)
        return 0

    mongo_ok = bool(payload.get("mongo", {}).get("ok"))
    s3 = payload.get("s3", {})
    s3_ok = bool(s3.get("ok"))
    print(f"服务状态：{payload.get('status', 'unknown')}")
    print(f"MongoDB：{'正常' if mongo_ok else '异常'}")
    print(f"RustFS：{'正常' if s3_ok else '异常'}")
    if s3.get("bucket"):
        print(f"存储桶：{s3['bucket']}")
    if s3.get("endpoint"):
        print(f"S3 Endpoint：{s3['endpoint']}")
    return 0


def _run_list(args: argparse.Namespace) -> int:
    with _client_from_args(args) as client:
        models = client.list_models()

    query = (args.search or "").strip().casefold()
    if query:
        models = [
            model
            for model in models
            if query in model.name.casefold() or query in model.id.casefold()
        ]
    if args.status:
        models = [model for model in models if model.status == args.status]

    if args.json:
        _print_json(
            {
                "items": [asdict(model) for model in models],
                "total": len(models),
            }
        )
        return 0

    if not models:
        print("没有匹配的模型。")
        return 0

    print(f"{'仓库 ID':<36}  {'状态':<9}  {'大小':>10}  {'文件':>5}")
    for model in models:
        print(
            f"{_shorten(model.name, 36):<36}  {model.status:<9}  "
            f"{_format_bytes(model.size_bytes):>10}  "
            f"{model.file_count:>5}"
        )
    return 0


def _print_model_details(details: ModelDetails) -> None:
    model = details.model
    print(f"仓库 ID：{model.name}")
    print(f"状态：{model.status}")
    print(f"来源文件夹：{model.source_folder}")
    print(f"S3 路径：s3://{model.bucket}/{model.prefix}/")
    print(f"文件数量：{model.file_count}")
    print(f"模型大小：{_format_bytes(model.size_bytes)}")
    print(f"更新时间：{model.updated_at or '-'}")
    if model.error:
        print(f"错误信息：{model.error}")
    if details.files:
        print("文件列表：")
        for item in details.files:
            print(f"  {item.relative_path:<48} {_format_bytes(item.size_bytes):>10}")


def _run_info(args: argparse.Namespace) -> int:
    with _client_from_args(args) as client:
        details = client.get_model(args.model)

    if args.json:
        _print_json(
            {
                **asdict(details.model),
                "files": [asdict(item) for item in details.files],
            }
        )
        return 0

    _print_model_details(details)
    return 0


def _run_rename(args: argparse.Namespace) -> int:
    with _client_from_args(args) as client:
        model = client.rename_model(args.model, args.repo_id)

    print(f"仓库 ID 已更新：{model.name}")
    return 0


def _run_upload(args: argparse.Namespace) -> int:
    folder = args.folder.expanduser().resolve()
    if not folder.exists():
        raise YunZhaiError(f"文件夹不存在：{folder}")
    if not folder.is_dir():
        raise YunZhaiError(f"路径不是文件夹：{folder}")

    files = sorted(
        (path for path in folder.rglob("*") if path.is_file()),
        key=lambda path: path.relative_to(folder).as_posix(),
    )
    if not files:
        raise YunZhaiError(f"文件夹中没有可上传的文件：{folder}")

    if args.name:
        try:
            model_name = normalize_repo_id(args.name)
        except ValueError as exc:
            raise YunZhaiError(str(exc)) from exc
    else:
        path_parts = [
            part
            for part in args.folder.expanduser().parts
            if part not in {"", ".", "..", args.folder.expanduser().anchor}
        ]
        if len(path_parts) < 2:
            raise YunZhaiError(
                "无法从当前路径推导仓库 ID，请使用 --repo-id 指定“命名空间/仓库名”，"
                "例如 Qwen/Qwen3.5-0.8B"
            )
        try:
            model_name = normalize_repo_id(f"{path_parts[-2]}/{folder.name}")
        except ValueError as exc:
            raise YunZhaiError(str(exc)) from exc

    total_bytes = sum(path.stat().st_size for path in files)
    show_progress = _progress_enabled(args)
    with _client_from_args(args) as client:
        existing = next(
            (
                model
                for model in client.list_models()
                if normalize_repo_reference(model.name).casefold()
                == model_name.casefold()
            ),
            None,
        )
        if existing is not None:
            if existing.status != "failed":
                raise YunZhaiError(
                    f"仓库已存在：{existing.name}（状态：{existing.status}）"
                )
            print(f"已清理上一次失败记录：{existing.name}")
            client.delete_model(existing.id, existing.name)

        model = client.create_model(model_name, folder.name)
        print(f"已创建仓库：{model.name}")

        try:
            for index, path in enumerate(files, start=1):
                relative_path = path.relative_to(folder).as_posix()
                print(
                    f"[{index}/{len(files)}] 上传 {relative_path} "
                    f"({_format_bytes(path.stat().st_size)})"
                )
                progress = None
                if show_progress:
                    progress = _new_progress_bar(
                        total=path.stat().st_size,
                        description=_shorten(relative_path, 36),
                    )

                def on_progress(current: int, _total: int | None) -> None:
                    if progress is not None:
                        progress.update(max(0, current - progress.n))

                try:
                    client.upload_file(
                        model.id,
                        path,
                        relative_path,
                        on_progress=on_progress if progress is not None else None,
                    )
                finally:
                    if progress is not None:
                        progress.close()
            completed = client.complete_model(model.id)
        except Exception as exc:
            try:
                client.fail_model(model.id, str(exc))
            except YunZhaiError:
                pass
            raise

    print(
        f"上传完成：{completed.name}，{completed.file_count} 个文件，"
        f"{_format_bytes(total_bytes)}"
    )
    return 0


def _safe_destination_path(name: str) -> Path:
    normalized = name.replace("\\", "/").strip().strip("/")
    parts = [part for part in normalized.split("/") if part not in {"", ".", ".."}]
    return Path(*parts) if parts else Path("model")


def _progress_enabled(args: argparse.Namespace) -> bool:
    return not args.no_progress and sys.stderr.isatty()


def _new_progress_bar(
    *,
    total: int,
    description: str,
    initial: int = 0,
) -> tqdm:
    return tqdm(
        total=total,
        initial=initial,
        desc=description,
        unit="B",
        unit_scale=True,
        unit_divisor=1024,
        dynamic_ncols=True,
        mininterval=0.1,
        miniters=1,
        leave=True,
        file=sys.stderr,
        bar_format=(
            "{desc}: {percentage:3.0f}%|{bar}| "
            "{n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]"
        ),
    )


def _run_download(args: argparse.Namespace) -> int:
    if args.destination and args.local_dir:
        args._parser.error("不能同时指定位置参数 destination 和 --local-dir")

    requested_destination = args.local_dir or args.destination
    with _client_from_args(args) as client:
        details = client.get_model(args.model)
        if not details.files:
            raise YunZhaiError(f"模型“{details.model.name}”没有可下载的文件")

        destination = (
            requested_destination.expanduser()
            if requested_destination
            else _safe_destination_path(details.model.name)
        )
        if destination.exists() and not destination.is_dir():
            raise YunZhaiError(f"下载路径不是文件夹：{destination}")
        destination.mkdir(parents=True, exist_ok=True)
        destination_root = destination.resolve()

        print(f"下载模型：{details.model.name}")
        total_downloaded = 0
        show_progress = _progress_enabled(args)
        for index, item in enumerate(details.files, start=1):
            target = (destination / item.relative_path).resolve()
            if not target.is_relative_to(destination_root):
                raise YunZhaiError(f"服务端返回了非法文件路径：{item.relative_path}")

            if target.exists() and target.stat().st_size == item.size_bytes:
                print(f"[{index}/{len(details.files)}] 已存在，跳过 {item.relative_path}")
                total_downloaded += item.size_bytes
                continue

            print(
                f"[{index}/{len(details.files)}] 下载 {item.relative_path} "
                f"({_format_bytes(item.size_bytes)})"
            )
            progress = None
            if show_progress:
                partial_file = target.with_name(f".{target.name}.part")
                initial = 0
                if partial_file.exists():
                    try:
                        initial = min(partial_file.stat().st_size, item.size_bytes)
                    except OSError:
                        initial = 0
                progress = _new_progress_bar(
                    total=item.size_bytes,
                    description=_shorten(item.relative_path, 36),
                    initial=initial,
                )

            def on_progress(current: int, _total: int | None) -> None:
                if progress is not None:
                    progress.update(max(0, current - progress.n))

            try:
                downloaded = client.download_file(
                    details.model.id,
                    item.relative_path,
                    target,
                    expected_size=item.size_bytes,
                    on_progress=on_progress if progress is not None else None,
                )
            finally:
                if progress is not None:
                    progress.close()

            total_downloaded += downloaded

    print(
        f"下载完成：{len(details.files)} 个文件，"
        f"{_format_bytes(total_downloaded)} -> {destination}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        return int(args.handler(args))
    except YunZhaiError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"文件操作失败：{exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("操作已取消。", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

