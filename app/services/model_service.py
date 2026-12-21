from __future__ import annotations

import logging
import mimetypes
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import BinaryIO

from botocore.exceptions import BotoCoreError, ClientError
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.core.exceptions import (
    BadRequestError,
    ConflictError,
    MongoUnavailableError,
    NotFoundError,
    RangeNotSatisfiableError,
    StorageUnavailableError,
)
from app.repositories.model_repository import ModelRepository
from app.schemas.model import (
    CreateModelRequest,
    ModelDetailsResponse,
    ModelFileResponse,
    ModelListResponse,
    ModelResponse,
    UpdateModelRequest,
    UploadModelFileResponse,
)
from app.storage.object_storage import ObjectStorage
from app.utils.files import normalize_relative_path, stream_size
from app.utils.model_identity import repo_id_key

logger = logging.getLogger("yunzhai")


@dataclass(frozen=True, slots=True)
class DownloadStream:
    body: BinaryIO
    content_length: int | None
    content_type: str
    content_range: str | None
    etag: str | None
    filename: str


class ModelService:
    def __init__(
        self,
        repository: ModelRepository,
        storage: ObjectStorage,
    ) -> None:
        self._repository = repository
        self._storage = storage

    @staticmethod
    def _normalize_path(relative_path: str) -> str:
        try:
            return normalize_relative_path(relative_path)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc

    @staticmethod
    def _mongo_unavailable(exc: Exception) -> MongoUnavailableError:
        logger.error("MongoDB 操作失败", exc_info=exc)
        return MongoUnavailableError()

    @staticmethod
    def _storage_unavailable(exc: Exception) -> StorageUnavailableError:
        logger.error("RustFS 操作失败", exc_info=exc)
        return StorageUnavailableError()

    def list_models(self) -> ModelListResponse:
        try:
            models = self._repository.list_models()
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        items = [ModelResponse.model_validate(model) for model in models]
        return ModelListResponse(
            items=items,
            total=len(items),
            total_bytes=sum(model.size_bytes for model in items),
        )

    def create_model(self, payload: CreateModelRequest) -> ModelResponse:
        source_folder = payload.source_folder or PurePosixPath(payload.name).name
        name_key = repo_id_key(payload.name)
        try:
            if self._repository.get_model_by_name_key(name_key):
                raise ConflictError(f"仓库名称已存在：{payload.name}")
            model = self._repository.create_model(
                payload.name,
                source_folder,
                self._storage.bucket,
            )
        except DuplicateKeyError as exc:
            raise ConflictError(f"仓库名称已存在：{payload.name}") from exc
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        return ModelResponse.model_validate(model)

    def rename_model(
        self,
        model_id: str,
        payload: UpdateModelRequest,
    ) -> ModelResponse:
        name_key = repo_id_key(payload.name)
        try:
            model = self._repository.get_model(model_id)
            if not model:
                raise NotFoundError("模型不存在")
            existing = self._repository.get_model_by_name_key(name_key)
            if existing and existing["id"] != model_id:
                raise ConflictError(f"仓库名称已存在：{payload.name}")
            updated = self._repository.rename_model(model_id, payload.name)
        except DuplicateKeyError as exc:
            raise ConflictError(f"仓库名称已存在：{payload.name}") from exc
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not updated:
            raise NotFoundError("模型不存在")
        return ModelResponse.model_validate(updated)

    def get_model_details(self, model_id: str) -> ModelDetailsResponse:
        try:
            model = self._repository.get_model(model_id)
            if not model:
                raise NotFoundError("模型不存在")
            files = self._repository.get_model_files(model_id)
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        return ModelDetailsResponse(
            **model,
            files=[
                ModelFileResponse.model_validate(file_record)
                for file_record in (files or [])
            ],
        )

    def get_download_stream(
        self,
        model_id: str,
        relative_path: str,
        range_header: str | None = None,
    ) -> DownloadStream:
        normalized_path = self._normalize_path(relative_path)

        try:
            model = self._repository.get_model(model_id)
            if not model:
                raise NotFoundError("模型不存在")
            file_record = self._repository.get_model_file(
                model_id,
                normalized_path,
            )
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not file_record:
            raise NotFoundError("模型文件不存在")

        try:
            response = self._storage.get_object(
                file_record["object_key"],
                range_header,
            )
        except ClientError as exc:
            error_status = exc.response.get("ResponseMetadata", {}).get(
                "HTTPStatusCode"
            )
            error_code = str(exc.response.get("Error", {}).get("Code", ""))
            if error_status == 416 or error_code in {
                "416",
                "InvalidRange",
                "RequestedRangeNotSatisfiable",
            }:
                raise RangeNotSatisfiableError(
                    file_record.get("size_bytes", 0)
                ) from exc
            if error_status == 404 or error_code in {
                "404",
                "NoSuchKey",
                "NotFound",
            }:
                raise NotFoundError("S3 中缺少对应模型文件") from exc
            raise self._storage_unavailable(exc) from exc
        except BotoCoreError as exc:
            raise self._storage_unavailable(exc) from exc

        content_length = response.get(
            "ContentLength",
            file_record.get("size_bytes"),
        )
        content_range = response.get("ContentRange")
        etag = response.get("ETag") or file_record.get("etag")

        return DownloadStream(
            body=response["Body"],
            content_length=(
                int(content_length) if content_length is not None else None
            ),
            content_type=file_record.get("content_type")
            or "application/octet-stream",
            content_range=str(content_range) if content_range else None,
            etag=str(etag) if etag else None,
            filename=PurePosixPath(normalized_path).name,
        )

    def upload_file(
        self,
        model_id: str,
        relative_path: str,
        file_object: BinaryIO,
        content_type: str | None,
    ) -> UploadModelFileResponse:
        normalized_path = self._normalize_path(relative_path)

        try:
            model = self._repository.get_model(model_id)
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not model:
            raise NotFoundError("模型不存在")

        object_key = f"{model['prefix']}/{normalized_path}"
        resolved_content_type = (
            content_type
            or mimetypes.guess_type(normalized_path)[0]
            or "application/octet-stream"
        )

        try:
            file_object.seek(0)
            size_bytes = stream_size(file_object)
            file_object.seek(0)
            etag = self._storage.upload_file(
                file_object,
                object_key,
                resolved_content_type,
            )
        except (BotoCoreError, ClientError) as exc:
            try:
                self._repository.fail_model(
                    model_id,
                    f"文件 {normalized_path} 写入 RustFS 失败",
                )
            except PyMongoError:
                pass
            raise self._storage_unavailable(exc) from exc

        try:
            updated_model = self._repository.record_file(
                model_id,
                normalized_path,
                object_key,
                size_bytes,
                resolved_content_type,
                etag,
            )
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        return UploadModelFileResponse(
            model_id=model_id,
            relative_path=normalized_path,
            object_key=object_key,
            size_bytes=size_bytes,
            etag=etag,
            model=(
                ModelResponse.model_validate(updated_model)
                if updated_model
                else None
            ),
        )

    def complete_model(self, model_id: str) -> ModelResponse:
        try:
            model, has_files = self._repository.complete_model(model_id)
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not model:
            raise NotFoundError("模型不存在")
        if not has_files:
            try:
                self._repository.fail_model(
                    model_id,
                    "模型目录中没有可上传的文件",
                )
            except PyMongoError as exc:
                raise self._mongo_unavailable(exc) from exc
            raise BadRequestError("模型目录中没有可上传的文件")

        return ModelResponse.model_validate(model)

    def fail_model(
        self,
        model_id: str,
        reason: str | None = None,
    ) -> ModelResponse:
        error_message = (reason or "").strip() or "浏览器端上传未完成"
        try:
            model = self._repository.fail_model(
                model_id,
                error_message,
            )
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not model:
            raise NotFoundError("模型不存在")
        return ModelResponse.model_validate(model)
