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
    DatabaseDetails,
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


def _add_repository_type_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--type",
        "--kind",
        dest="kind",
        choices=("model", "database"),
        default="model",
        help="仓库类型：model（模型仓库）或 database（数据仓库），默认 model",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yunzhai",
        description="云斋命令行工具：上传、下载和管理模型仓库与数据仓库。",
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
        help="上传本地模型或数据库文件夹",
        description=(
            "选择本地文件夹或数据库备份文件，直接分片上传到 RustFS 私有仓。"
            "使用 --model 或 --dataset 明确指定仓库类型和仓库 ID。"
        ),
    )
    upload.add_argument(
        "folder",
        type=Path,
        help="本地模型或数据库文件夹；数据库也可直接传入单个备份文件",
    )
    upload.add_argument(
        "--repo-id",
        "--repo_id",
        "--name",
        "-n",
        dest="name",
        help="仓库 ID（命名空间/仓库名）；默认取文件夹路径最后两级",
    )
    upload_selectors = upload.add_mutually_exclusive_group()
    upload_selectors.add_argument(
        "--model",
        dest="model_repo",
        metavar="REPO_ID",
        help="上传为模型仓库并指定仓库 ID（命名空间/模型名）",
    )
    upload_selectors.add_argument(
        "--dataset",
        "--database",
        dest="dataset_repo",
        metavar="REPO_ID",
        help="上传为数据仓库并指定仓库 ID（命名空间/数据库名）",
    )
    upload.add_argument(
        "--no-progress",
        action="store_true",
        help="隐藏上传进度条",
    )
    _add_repository_type_option(upload)
    _add_runtime_options(upload)
    upload.set_defaults(handler=_run_upload, _parser=upload)

    download = subparsers.add_parser(
        "download",
        aliases=["pull"],
        help="下载模型或数据库到本地目录",
        description=(
            "使用 --model 或 --dataset 指定仓库并下载全部文件，支持中断续传。"
            "例如：yunzhai download --dataset mysql/prod-backup --local_dir ./mysql/prod-backup"
        ),
    )
    download.add_argument(
        "repository",
        nargs="?",
        help="兼容旧写法的仓库 ID；推荐改用 --model 或 --dataset",
    )
    download.add_argument(
        "destination",
        nargs="?",
        type=Path,
        help="兼容旧写法的本地保存目录；推荐使用 --local_dir",
    )
    download_selectors = download.add_mutually_exclusive_group()
    download_selectors.add_argument(
        "--model",
        dest="model_repo",
        metavar="REPO_ID",
        help="下载模型仓库，例如 deepseek-ai/DeepSeek-V4.1-Flash-1214",
    )
    download_selectors.add_argument(
        "--dataset",
        "--database",
        dest="dataset_repo",
        metavar="REPO_ID",
        help="下载数据仓库，例如 mysql/prod-backup",
    )
    download.add_argument(
        "--local_dir",
        "--local-dir",
        "-o",
        type=Path,
        help="本地保存目录，例如 ./mysql/prod-backup",
    )
    download.add_argument(
        "--no-progress",
        action="store_true",
        help="隐藏下载进度条",
    )
    _add_repository_type_option(download)
    _add_runtime_options(download)
    download.set_defaults(handler=_run_download, _parser=download)

    list_models = subparsers.add_parser(
        "list",
        aliases=["ls"],
        help="列出模型仓库或数据仓库",
        description="列出云斋仓库中的模型或数据库。",
    )
    list_models.add_argument("--search", "-q", help="按仓库 ID 搜索")
    list_models.add_argument(
        "--status",
        choices=("uploading", "ready", "failed"),
        help="按状态筛选",
    )
    list_models.add_argument("--json", action="store_true", help="输出 JSON")
    _add_repository_type_option(list_models)
    _add_runtime_options(list_models)
    list_models.set_defaults(handler=_run_list)

    info = subparsers.add_parser(
        "info",
        help="查看模型或数据库详情",
        description="查看指定仓库的元数据和文件列表。",
    )
    info.add_argument("model", help="仓库 ID（命名空间/仓库名）")
    info.add_argument("--json", action="store_true", help="输出 JSON")
    _add_repository_type_option(info)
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
    _add_repository_type_option(rename)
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


def _is_database(args: argparse.Namespace) -> bool:
    return getattr(args, "kind", "model") == "database"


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
    is_database = _is_database(args)
    label = "数据库" if is_database else "模型"
    with _client_from_args(args) as client:
        models = (
            client.list_databases()
            if is_database
            else client.list_models()
        )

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
        print(f"没有匹配的{label}。")
        return 0

    print(f"{'仓库 ID':<36}  {'状态':<9}  {'大小':>10}  {'文件':>5}")
    for model in models:
        print(
            f"{_shorten(model.name, 36):<36}  {model.status:<9}  "
            f"{_format_bytes(model.size_bytes):>10}  "
            f"{model.file_count:>5}"
        )
    return 0


def _print_repository_details(
    details: ModelDetails | DatabaseDetails,
    *,
    is_database: bool = False,
) -> None:
    resource = details.database if is_database else details.model
    print(f"仓库 ID：{resource.name}")
    if is_database:
        print("仓库类型：数据库")
    print(f"状态：{resource.status}")
    print(f"来源文件夹：{resource.source_folder}")
    print(f"S3 路径：s3://{resource.bucket}/{resource.prefix}/")
    print(f"文件数量：{resource.file_count}")
    size_label = "数据库大小" if is_database else "模型大小"
    print(f"{size_label}：{_format_bytes(resource.size_bytes)}")
    print(f"更新时间：{resource.updated_at or '-'}")
    if resource.error:
        print(f"错误信息：{resource.error}")
    if details.files:
        print("文件列表：")
        for item in details.files:
            print(f"  {item.relative_path:<48} {_format_bytes(item.size_bytes):>10}")


def _run_info(args: argparse.Namespace) -> int:
    is_database = _is_database(args)
    with _client_from_args(args) as client:
        details = (
            client.get_database(args.model)
            if is_database
            else client.get_model(args.model)
        )

    resource = details.database if is_database else details.model
    if args.json:
        _print_json(
            {
                **asdict(resource),
                "files": [asdict(item) for item in details.files],
            }
        )
        return 0

    _print_repository_details(details, is_database=is_database)
    return 0


def _run_rename(args: argparse.Namespace) -> int:
    with _client_from_args(args) as client:
        model = (
            client.rename_database(args.model, args.repo_id)
            if _is_database(args)
            else client.rename_model(args.model, args.repo_id)
        )

    print(f"仓库 ID 已更新：{model.name}")
    return 0


def _run_upload(args: argparse.Namespace) -> int:
    if args.dataset_repo and args.name:
        raise YunZhaiError("--dataset 不能与 --repo-id 同时使用")
    if args.model_repo and args.name:
        raise YunZhaiError("--model 不能与 --repo-id 同时使用")

    if args.dataset_repo:
        is_database = True
        explicit_name = args.dataset_repo
    elif args.model_repo:
        if getattr(args, "kind", "model") == "database":
            raise YunZhaiError("--model 不能与 --type database 同时使用")
        is_database = False
        explicit_name = args.model_repo
    else:
        is_database = _is_database(args)
        explicit_name = args.name

    upload_path = args.folder.expanduser().resolve()
    if not upload_path.exists():
        raise YunZhaiError(f"路径不存在：{upload_path}")

    is_single_file = upload_path.is_file()
    if is_single_file:
        if not is_database:
            raise YunZhaiError(f"路径不是文件夹：{upload_path}")
        source_folder = upload_path.name
        file_root = upload_path.parent
        files = [upload_path]
    else:
        source_folder = upload_path.name
        file_root = upload_path
        files = sorted(
            (path for path in file_root.rglob("*") if path.is_file()),
            key=lambda path: path.relative_to(file_root).as_posix(),
        )

    if not files:
        raise YunZhaiError(f"文件夹中没有可上传的文件：{file_root}")

    if explicit_name:
        try:
            model_name = normalize_repo_id(explicit_name)
        except ValueError as exc:
            raise YunZhaiError(str(exc)) from exc
    else:
        path_parts = [
            part
            for part in upload_path.parts
            if part not in {"", ".", "..", upload_path.anchor}
        ]
        if len(path_parts) < 2:
            raise YunZhaiError(
                "无法从当前路径推导仓库 ID，请使用 --repo-id 指定“命名空间/仓库名”，"
                "例如 mysql/prod-backup"
            )
        repository_name = (
            upload_path.stem if is_single_file else upload_path.name
        )
        try:
            model_name = normalize_repo_id(
                f"{path_parts[-2]}/{repository_name}"
            )
        except ValueError as exc:
            raise YunZhaiError(str(exc)) from exc

    total_bytes = sum(path.stat().st_size for path in files)
    show_progress = _progress_enabled(args)
    with _client_from_args(args) as client:
        existing = next(
            (
                model
                for model in (
                    client.list_databases()
                    if is_database
                    else client.list_models()
                )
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
            if is_database:
                client.delete_database(existing.id, existing.name)
            else:
                client.delete_model(existing.id, existing.name)

        model = (
            client.create_database(model_name, source_folder)
            if is_database
            else client.create_model(model_name, source_folder)
        )
        print(f"已创建仓库：{model.name}")

        try:
            for index, path in enumerate(files, start=1):
                relative_path = path.relative_to(file_root).as_posix()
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
                    if is_database:
                        client.upload_database_file(
                            model.id,
                            path,
                            relative_path,
                            on_progress=(
                                on_progress if progress is not None else None
                            ),
                        )
                    else:
                        client.upload_file(
                            model.id,
                            path,
                            relative_path,
                            on_progress=(
                                on_progress if progress is not None else None
                            ),
                        )
                finally:
                    if progress is not None:
                        progress.close()
            completed = (
                client.complete_database(model.id)
                if is_database
                else client.complete_model(model.id)
            )
        except Exception as exc:
            try:
                if is_database:
                    client.fail_database(model.id, str(exc))
                else:
                    client.fail_model(model.id, str(exc))
            except YunZhaiError:
                pass
            raise

    print(
        f"上传完成：{completed.name}，{completed.file_count} 个文件，"
        f"{_format_bytes(total_bytes)}"
    )
    return 0


def _safe_destination_path(name: str, fallback: str = "model") -> Path:
    normalized = name.replace("\\", "/").strip().strip("/")
    parts = [part for part in normalized.split("/") if part not in {"", ".", ".."}]
    return Path(*parts) if parts else Path(fallback)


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
    if args.model_repo or args.dataset_repo:
        is_database = bool(args.dataset_repo)
        if args.model_repo and _is_database(args):
            args._parser.error("--model 不能与 --type database 同时使用")
        reference = args.dataset_repo or args.model_repo
        if args.destination is not None:
            args._parser.error("位置保存目录过多，请使用 --local_dir")
        if args.repository and args.local_dir:
            args._parser.error("不能同时指定位置保存目录和 --local_dir")
        requested_destination = (
            args.local_dir
            or (Path(args.repository) if args.repository else None)
        )
    else:
        if args.destination and args.local_dir:
            args._parser.error("不能同时指定位置参数 destination 和 --local-dir")
        if not args.repository:
            args._parser.error("请使用 --model 或 --dataset 指定要下载的仓库")
        is_database = _is_database(args)
        reference = args.repository
        requested_destination = args.local_dir or args.destination

    resource_label = "数据库" if is_database else "模型"
    with _client_from_args(args) as client:
        details = (
            client.get_database(reference)
            if is_database
            else client.get_model(reference)
        )
        resource = details.database if is_database else details.model
        if not details.files:
            raise YunZhaiError(f"{resource_label}“{resource.name}”没有可下载的文件")

        destination = (
            requested_destination.expanduser()
            if requested_destination
            else _safe_destination_path(
                resource.name,
                "database" if is_database else "model",
            )
        )
        if destination.exists() and not destination.is_dir():
            raise YunZhaiError(f"下载路径不是文件夹：{destination}")
        destination.mkdir(parents=True, exist_ok=True)
        destination_root = destination.resolve()

        print(f"下载{resource_label}：{resource.name}")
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
                if is_database:
                    downloaded = client.download_database_file(
                        resource.id,
                        item.relative_path,
                        target,
                        expected_size=item.size_bytes,
                        on_progress=(
                            on_progress if progress is not None else None
                        ),
                    )
                else:
                    downloaded = client.download_file(
                        resource.id,
                        item.relative_path,
                        target,
                        expected_size=item.size_bytes,
                        on_progress=(
                            on_progress if progress is not None else None
                        ),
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

