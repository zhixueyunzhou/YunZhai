from __future__ import annotations

import logging
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, BinaryIO

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from pymongo.errors import PyMongoError
from starlette.concurrency import run_in_threadpool

from app.config import PROJECT_ROOT, settings
from app.repository import ModelRepository
from app.storage import ObjectStorage

logger = logging.getLogger("yunzhai")

repository = ModelRepository(settings)
storage = ObjectStorage(settings)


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
