from __future__ import annotations

import asyncio
import logging
import mimetypes
import os
import sys
import threading
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any, BinaryIO
from urllib.parse import quote

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool

from app.config import (
    PROJECT_ROOT,
    read_env_settings,
    settings,
    write_env_settings,
)
from app.repository import ModelRepository
from app.runtime import resolve_public_endpoint
from app.storage import ObjectStorage

logger = logging.getLogger("yunzhai")

repository = ModelRepository(settings)
storage = ObjectStorage(settings)
settings_lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        await run_in_threadpool(repository.initialize)
    except Exception:
        logger.exception("MongoDB 初始化失败，服务仍会启动并在请求时返回具体错误")

    try:
        await run_in_threadpool(storage.ensure_bucket)
    except Exception:
        logger.exception("RustFS 存储桶初始化失败，服务仍会启动并在请求时返回具体错误")

    yield
    repository.close()
    storage.close()


app = FastAPI(
    title="云斋 API",
    version="0.1.0",
    description="本地模型上传与 S3 私有仓管理",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateModelRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    source_folder: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("模型名称不能为空")
        return normalized

    @field_validator("source_folder")
    @classmethod
    def normalize_folder(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class UpdateSettingsRequest(BaseModel):
    s3_endpoint_url: str = Field(min_length=1, max_length=500)
    s3_access_key: str = Field(min_length=1, max_length=500)
    s3_secret_key: str | None = Field(default=None, max_length=500)
    s3_bucket: str = Field(min_length=1, max_length=255)
    s3_region: str = Field(min_length=1, max_length=100)
    mongo_uri: str = Field(min_length=1, max_length=1000)
    mongo_db: str = Field(min_length=1, max_length=200)
    public_endpoint: str | None = Field(default=None, max_length=500)
    cors_origins: list[str] = Field(default_factory=list, max_length=50)

    @field_validator(
        "s3_endpoint_url",
        "s3_access_key",
        "s3_bucket",
        "s3_region",
        "mongo_uri",
        "mongo_db",
    )
    @classmethod
    def strip_required_fields(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("配置项不能为空")
        return normalized

    @field_validator("s3_secret_key", "public_endpoint")
    @classmethod
    def strip_optional_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("s3_endpoint_url")
    @classmethod
    def validate_s3_endpoint(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("S3 Endpoint 必须以 http:// 或 https:// 开头")
        return value

    @field_validator("mongo_uri")
    @classmethod
    def validate_mongo_uri(cls, value: str) -> str:
        if not value.startswith(("mongodb://", "mongodb+srv://")):
            raise ValueError("MongoDB URI 必须以 mongodb:// 或 mongodb+srv:// 开头")
        return value

    @field_validator("public_endpoint")
    @classmethod
    def validate_public_endpoint(cls, value: str | None) -> str | None:
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("公开访问地址必须以 http:// 或 https:// 开头")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, values: list[str]) -> list[str]:
        normalized: list[str] = []
        for value in values:
            origin = value.strip().rstrip("/")
            if not origin:
                continue
            if not origin.startswith(("http://", "https://")):
                raise ValueError("CORS Origin 必须以 http:// 或 https:// 开头")
            if origin not in normalized:
                normalized.append(origin)
        return normalized


def normalize_relative_path(value: str) -> str:
    normalized = value.replace("\\", "/").strip()
    segments: list[str] = []

    for segment in normalized.split("/"):
        if segment in {"", "."}:
            continue
        if segment == ".." or "\x00" in segment:
            raise ValueError("文件相对路径不合法")
        segments.append(segment)

    if not segments:
        raise ValueError("文件相对路径不能为空")

    result = "/".join(segments)
    if len(result) > 1000:
        raise ValueError("文件相对路径过长")
    return result


def stream_size(file_object: BinaryIO) -> int:
    file_object.seek(0, 2)
    size = file_object.tell()
    file_object.seek(0)
    return size


def mongo_unavailable(exc: Exception) -> HTTPException:
    logger.exception("MongoDB 操作失败", exc_info=exc)
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="MongoDB 暂时不可用，请检查数据库连接",
    )


def storage_unavailable(exc: Exception) -> HTTPException:
    logger.exception("RustFS 操作失败", exc_info=exc)
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="RustFS 暂时不可用，请检查对象存储连接",
    )


def serialize_settings(config: Any, *, restart_required: bool = False) -> dict[str, Any]:
    return {
        "s3_endpoint_url": config.s3_endpoint_url,
        "s3_access_key": config.s3_access_key,
        "s3_secret_key_configured": bool(config.s3_secret_key),
        "s3_bucket": config.s3_bucket,
        "s3_region": config.s3_region,
        "mongo_uri": config.mongo_uri,
        "mongo_db": config.mongo_db,
        "public_endpoint": config.public_endpoint or "",
        "cors_origins": list(config.cors_origins),
        "restart_required": restart_required,
    }


def build_updated_settings(
    current: Any,
    payload: UpdateSettingsRequest,
) -> Any:
    return replace(
        current,
        s3_endpoint_url=payload.s3_endpoint_url,
        s3_access_key=payload.s3_access_key,
        s3_secret_key=payload.s3_secret_key or current.s3_secret_key,
        s3_bucket=payload.s3_bucket,
        s3_region=payload.s3_region,
        mongo_uri=payload.mongo_uri,
        mongo_db=payload.mongo_db,
        public_endpoint=payload.public_endpoint,
        cors_origins=tuple(payload.cors_origins),
    )


def restart_invocation() -> tuple[str, list[str]]:
    argv = list(sys.orig_argv or [sys.executable, *sys.argv])
    return sys.executable, argv


def perform_service_restart() -> None:
    executable, argv = restart_invocation()
    try:
        repository.close()
        storage.close()
    finally:
        os.execv(executable, argv)


def schedule_service_restart(delay: float = 1.0) -> None:
    timer = threading.Timer(delay, perform_service_restart)
    timer.daemon = True
    timer.start()


@app.get("/api/health")
async def health() -> dict[str, Any]:
    mongo_ok = True
    s3_ok = True

    try:
        await run_in_threadpool(repository.ping)
    except Exception as exc:
        logger.warning("MongoDB 健康检查失败: %s", type(exc).__name__)
        mongo_ok = False

    try:
        await run_in_threadpool(storage.ping)
    except Exception as exc:
        logger.warning("RustFS 健康检查失败: %s", type(exc).__name__)
        s3_ok = False

    return {
        "status": "ok" if mongo_ok and s3_ok else "degraded",
        "mongo": {"ok": mongo_ok},
        "s3": {
            "ok": s3_ok,
            "bucket": storage.bucket,
            "endpoint": storage.endpoint_url,
        },
    }


@app.get("/api/runtime")
async def runtime(request: Request) -> dict[str, str]:
    forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip()
    scheme = forwarded_proto or request.url.scheme
    request_host = request.headers.get("host") or request.url.netloc
    return {
        "public_endpoint": resolve_public_endpoint(
            configured_endpoint=settings.public_endpoint,
            request_host=request_host,
            scheme=scheme,
        )
    }


@app.get("/api/settings")
async def get_settings() -> dict[str, Any]:
    saved = await run_in_threadpool(read_env_settings)
    return serialize_settings(saved, restart_required=saved != settings)


@app.put("/api/settings")
async def update_settings(payload: UpdateSettingsRequest) -> dict[str, Any]:
    async with settings_lock:
        saved = await run_in_threadpool(read_env_settings)
        candidate = build_updated_settings(saved, payload)

        new_repository = ModelRepository(candidate)
        try:
            await run_in_threadpool(new_repository.initialize)
        except PyMongoError as exc:
            await run_in_threadpool(new_repository.close)
            logger.warning("新 MongoDB 配置连接失败: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="MongoDB 连接验证失败，配置未保存",
            ) from exc

        new_storage = ObjectStorage(candidate)
        try:
            await run_in_threadpool(new_storage.ensure_bucket)
        except (BotoCoreError, ClientError) as exc:
            await run_in_threadpool(new_repository.close)
            logger.warning("新 RustFS 配置连接失败: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="RustFS 连接验证失败，配置未保存",
            ) from exc
        finally:
            await run_in_threadpool(new_storage.close)
        await run_in_threadpool(new_repository.close)

        try:
            await run_in_threadpool(write_env_settings, candidate)
        except OSError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="写入 .env 配置文件失败",
            ) from exc

        return serialize_settings(
            candidate,
            restart_required=candidate != settings,
        )


@app.post("/api/system/restart", status_code=status.HTTP_202_ACCEPTED)
async def restart_service() -> dict[str, bool]:
    schedule_service_restart()
    return {"restarting": True}


@app.get("/api/models")
async def list_models() -> dict[str, Any]:
    try:
        models = await run_in_threadpool(repository.list_models)
    except PyMongoError as exc:
        raise mongo_unavailable(exc) from exc

    return {
        "items": models,
        "total": len(models),
        "total_bytes": sum(model["size_bytes"] for model in models),
    }


@app.post("/api/models", status_code=status.HTTP_201_CREATED)
async def create_model(payload: CreateModelRequest) -> dict[str, Any]:
    source_folder = payload.source_folder or payload.name
    try:
        return await run_in_threadpool(
            repository.create_model,
            payload.name,
            source_folder,
            storage.bucket,
        )
    except PyMongoError as exc:
        raise mongo_unavailable(exc) from exc


@app.get("/api/models/{model_id}")
async def get_model(model_id: str) -> dict[str, Any]:
    try:
        model = await run_in_threadpool(repository.get_model, model_id)
        if not model:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="模型不存在")
        files = await run_in_threadpool(repository.get_model_files, model_id)
    except PyMongoError as exc:
        raise mongo_unavailable(exc) from exc

    return {**model, "files": files or []}


@app.get("/api/models/{model_id}/files/{relative_path:path}")
async def download_model_file(
    model_id: str,
    relative_path: str,
    download: bool = Query(default=False),
    range_header: str | None = Header(default=None, alias="Range"),
) -> StreamingResponse:
    try:
        normalized_path = normalize_relative_path(relative_path)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        model = await run_in_threadpool(repository.get_model, model_id)
        if not model:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="模型不存在")
        file_record = await run_in_threadpool(
            repository.get_model_file,
            model_id,
            normalized_path,
        )
    except PyMongoError as exc:
        raise mongo_unavailable(exc) from exc

    if not file_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="模型文件不存在")

    try:
        response = await run_in_threadpool(
            storage.get_object,
            file_record["object_key"],
            range_header,
        )
    except ClientError as exc:
        error_status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        error_code = str(exc.response.get("Error", {}).get("Code", ""))
        if error_status == 416 or error_code in {
            "416",
            "InvalidRange",
            "RequestedRangeNotSatisfiable",
        }:
            raise HTTPException(
                status_code=status.HTTP_416_RANGE_NOT_SATISFIABLE,
                detail="下载范围无效",
                headers={
                    "Content-Range": f"bytes */{file_record.get('size_bytes', 0)}",
                },
            ) from exc
        if error_status == 404 or error_code in {"404", "NoSuchKey", "NotFound"}:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="S3 中缺少对应模型文件",
            ) from exc
        raise storage_unavailable(exc) from exc
    except BotoCoreError as exc:
        raise storage_unavailable(exc) from exc

    body = response["Body"]

    def iterate_object():
        try:
            while chunk := body.read(1024 * 1024):
                yield chunk
        finally:
            body.close()

    headers: dict[str, str] = {"Accept-Ranges": "bytes"}
    content_length = response.get("ContentLength", file_record.get("size_bytes"))
    if content_length is not None:
        headers["Content-Length"] = str(content_length)
    content_range = response.get("ContentRange")
    if content_range:
        headers["Content-Range"] = str(content_range)
    etag = response.get("ETag") or file_record.get("etag")
    if etag:
        headers["ETag"] = str(etag)
    if download:
        filename = Path(normalized_path).name
        ascii_filename = "".join(
            character if 32 <= ord(character) < 127 and character not in {'"', "\\"} else "_"
            for character in filename
        ) or "download.bin"
        headers["Content-Disposition"] = (
            f"attachment; filename=\"{ascii_filename}\"; "
            f"filename*=UTF-8''{quote(filename, safe='')}"
        )

    response_status = (
        status.HTTP_206_PARTIAL_CONTENT
        if content_range
        else status.HTTP_200_OK
    )

    return StreamingResponse(
        iterate_object(),
        media_type=file_record.get("content_type") or "application/octet-stream",
        headers=headers,
        status_code=response_status,
    )


@app.post("/api/models/{model_id}/files")
async def upload_model_file(
    model_id: str,
    relative_path: str = Form(...),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    try:
        normalized_path = normalize_relative_path(relative_path)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    try:
        model = await run_in_threadpool(repository.get_model, model_id)
    except PyMongoError as exc:
        raise mongo_unavailable(exc) from exc

    if not model:
        await file.close()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="模型不存在")

    object_key = f"{model['prefix']}/{normalized_path}"
    content_type = (
        file.content_type
        or mimetypes.guess_type(normalized_path)[0]
        or "application/octet-stream"
    )

    try:
        await file.seek(0)
        size_bytes = await run_in_threadpool(stream_size, file.file)
        await file.seek(0)
        etag = await run_in_threadpool(
            storage.upload_file,
            file.file,
            object_key,
            content_type,
        )
    except (BotoCoreError, ClientError) as exc:
        try:
            await run_in_threadpool(
                repository.fail_model,
                model_id,
                f"文件 {normalized_path} 写入 RustFS 失败",
            )
        except PyMongoError:
            pass
        raise storage_unavailable(exc) from exc
    finally:
        await file.close()

    try:
        updated_model = await run_in_threadpool(
            repository.record_file,
            model_id,
            normalized_path,
            object_key,
            size_bytes,
            content_type,
            etag,
        )
    except PyMongoError as exc:
        raise mongo_unavailable(exc) from exc

    return {
        "model_id": model_id,
        "relative_path": normalized_path,
        "object_key": object_key,
        "size_bytes": size_bytes,
        "etag": etag,
        "model": updated_model,
    }


@app.post("/api/models/{model_id}/complete")
async def complete_model(model_id: str) -> dict[str, Any]:
    try:
        model, has_files = await run_in_threadpool(repository.complete_model, model_id)
    except PyMongoError as exc:
        raise mongo_unavailable(exc) from exc

    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="模型不存在")
    if not has_files:
        await run_in_threadpool(
            repository.fail_model,
            model_id,
            "模型目录中没有可上传的文件",
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="模型目录中没有可上传的文件",
        )

    return model


@app.post("/api/models/{model_id}/fail")
async def fail_model(
    model_id: str,
    reason: str | None = Query(default=None, max_length=500),
) -> dict[str, Any]:
    error_message = (reason or "").strip() or "浏览器端上传未完成"
    try:
        model = await run_in_threadpool(
            repository.fail_model,
            model_id,
            error_message,
        )
    except PyMongoError as exc:
        raise mongo_unavailable(exc) from exc

    if not model:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="模型不存在")
    return model


frontend_dist = PROJECT_ROOT / "ui" / "dist"
if (frontend_dist / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_frontend(full_path: str) -> FileResponse:
    if full_path.startswith("api/"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="接口不存在")

    index_file = frontend_dist / "index.html"
    if not index_file.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="前端尚未构建，请在 ui 目录运行 npm run build",
        )

    if full_path:
        candidate = (frontend_dist / full_path).resolve()
        if candidate.is_relative_to(frontend_dist.resolve()) and candidate.is_file():
            return FileResponse(candidate)

    return FileResponse(index_file)
