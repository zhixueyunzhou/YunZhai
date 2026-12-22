from __future__ import annotations

import logging
import mimetypes
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import BinaryIO
from uuid import uuid4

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
    CompleteFileUploadRequest,
    CreateModelRequest,
    DeleteModelRequest,
    DeleteModelResponse,
    ModelDetailsResponse,
    ModelFileResponse,
    ModelListResponse,
    ModelResponse,
    StartFileUploadPartResponse,
    StartFileUploadRequest,
    StartFileUploadResponse,
    UpdateModelRequest,
    UploadModelFileResponse,
)
from app.storage.object_storage import PRESIGN_EXPIRES_SECONDS, ObjectStorage
from app.utils.files import normalize_relative_path, stream_size
from app.utils.model_identity import repo_id_key
from app.utils.model_tags import (
    MODEL_METADATA_VERSION,
    ModelTagProfile,
    build_model_metadata_profile,
    normalize_model_facets,
    parse_gguf_metadata,
    parse_safetensors_header,
    parse_safetensors_header_size,
    select_weight_file,
)

logger = logging.getLogger("yunzhai")

GGUF_METADATA_READ_BYTES = 2 * 1024 * 1024
SAFETENSORS_HEADER_PROBE_BYTES = 64 * 1024


@dataclass(frozen=True, slots=True)
class DownloadStream:
    body: BinaryIO
    content_length: int | None
    content_type: str
    content_range: str | None
    etag: str | None
    filename: str


class ModelService:
    RESOURCE_LABEL = "模型"
    FILE_LABEL = "模型文件"
    RESPONSE_MODEL = ModelResponse
    LIST_RESPONSE_MODEL = ModelListResponse
    DETAILS_RESPONSE_MODEL = ModelDetailsResponse
    FILE_RESPONSE_MODEL = ModelFileResponse

    def __init__(
        self,
        repository: ModelRepository,
        storage: ObjectStorage,
    ) -> None:
        self._repository = repository
        self._storage = storage

    def _list_repository_resources(self) -> list[dict]:
        return self._repository.list_models()

    def _get_repository_resource(self, resource_id: str) -> dict | None:
        return self._repository.get_model(resource_id)

    def _get_repository_resource_by_name_key(
        self,
        name_key: str,
    ) -> dict | None:
        return self._repository.get_model_by_name_key(name_key)

    def _create_repository_resource(
        self,
        name: str,
        source_folder: str,
        bucket: str,
    ) -> dict:
        return self._repository.create_model(name, source_folder, bucket)

    def _rename_repository_resource(
        self,
        resource_id: str,
        name: str,
    ) -> dict | None:
        return self._repository.rename_model(resource_id, name)

    def _list_repository_files(
        self,
        resource_id: str,
    ) -> list[dict] | None:
        return self._repository.get_model_files(resource_id)

    def _get_repository_file(
        self,
        resource_id: str,
        relative_path: str,
    ) -> dict | None:
        return self._repository.get_model_file(resource_id, relative_path)

    def _record_repository_file(
        self,
        resource_id: str,
        relative_path: str,
        object_key: str,
        size_bytes: int,
        content_type: str,
        etag: str | None,
    ) -> dict | None:
        return self._repository.record_file(
            resource_id,
            relative_path,
            object_key,
            size_bytes,
            content_type,
            etag,
        )

    def _delete_repository_resource(self, resource_id: str) -> bool:
        return self._repository.delete_model(resource_id)

    def _complete_repository_resource(
        self,
        resource_id: str,
    ) -> tuple[dict | None, bool]:
        return self._repository.complete_model(resource_id)

    def _fail_repository_resource(
        self,
        resource_id: str,
        error: str,
    ) -> dict | None:
        return self._repository.fail_model(resource_id, error)

    def _resource_response(self, resource: dict) -> ModelResponse:
        return self.RESPONSE_MODEL.model_validate(resource)

    def _list_response(self, resources: list[dict]) -> ModelListResponse:
        items = [self._resource_response(resource) for resource in resources]
        return self.LIST_RESPONSE_MODEL(
            items=items,
            total=len(items),
            total_bytes=sum(item.size_bytes for item in items),
        )

    def _details_response(
        self,
        resource: dict,
        files: list[dict] | None,
    ) -> ModelDetailsResponse:
        return self.DETAILS_RESPONSE_MODEL(
            **resource,
            files=[
                self.FILE_RESPONSE_MODEL.model_validate(file_record)
                for file_record in (files or [])
            ],
        )

    def _upload_response(
        self,
        *,
        resource_id: str,
        relative_path: str,
        object_key: str,
        size_bytes: int,
        etag: str | None,
        resource: dict | None,
    ) -> UploadModelFileResponse:
        return UploadModelFileResponse(
            model_id=resource_id,
            relative_path=relative_path,
            object_key=object_key,
            size_bytes=size_bytes,
            etag=etag,
            model=self._resource_response(resource) if resource else None,
        )

    def _delete_response(
        self,
        *,
        resource_id: str,
        name: str,
        deleted_objects: int,
    ) -> DeleteModelResponse:
        return DeleteModelResponse(
            id=resource_id,
            name=name,
            deleted_objects=deleted_objects,
        )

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

    def _read_storage_bytes(
        self,
        object_key: str,
        start: int,
        length: int,
        total_size: int,
    ) -> bytes:
        if start < 0 or length <= 0 or total_size <= 0 or start >= total_size:
            return b""
        end = min(total_size - 1, start + length - 1)
        if end < start:
            return b""

        getter = getattr(self._storage, "get_object", None)
        if not callable(getter):
            return b""

        response = None
        try:
            response = getter(object_key, f"bytes={start}-{end}")
            body = response.get("Body") if isinstance(response, dict) else None
            if body is None:
                return b""
            return body.read(end - start + 1)
        except (BotoCoreError, ClientError, KeyError, OSError, AttributeError):
            return b""
        finally:
            if response is not None and isinstance(response, dict):
                body = response.get("Body")
                close = getattr(body, "close", None)
                if callable(close):
                    close()

    def _read_weight_profile(
        self,
        file_record: dict,
        reference_names: list[object],
    ) -> ModelTagProfile:
        relative_path = str(file_record.get("relative_path") or "").lower()
        object_key = str(file_record.get("object_key") or "")
        size_bytes = int(file_record.get("size_bytes") or 0)
        if not object_key or size_bytes <= 0:
            return ModelTagProfile()

        if relative_path.endswith(".gguf"):
            header = self._read_storage_bytes(
                object_key,
                0,
                min(size_bytes, GGUF_METADATA_READ_BYTES),
                size_bytes,
            )
            return parse_gguf_metadata(header, reference_names)

        if relative_path.endswith(".safetensors"):
            probe = self._read_storage_bytes(
                object_key,
                0,
                min(size_bytes, SAFETENSORS_HEADER_PROBE_BYTES),
                size_bytes,
            )
            header_size = parse_safetensors_header_size(probe)
            if header_size is None:
                return ModelTagProfile()
            if header_size + 8 <= len(probe):
                raw_header = probe[8 : 8 + header_size]
            else:
                raw_header = self._read_storage_bytes(
                    object_key,
                    8,
                    header_size,
                    size_bytes,
                )
            return parse_safetensors_header(
                raw_header[:header_size],
                reference_names,
            )

        return ModelTagProfile()

    def _index_model_tags(
        self,
        model: dict,
        files: list[dict] | None = None,
    ) -> dict:
        if (
            model.get("tags_indexed")
            and model.get("tags")
            and model.get("metadata_version") == MODEL_METADATA_VERSION
        ):
            return model

        if files is None:
            get_files = getattr(self._repository, "get_model_files", None)
            if callable(get_files):
                try:
                    files = get_files(str(model["id"])) or []
                except PyMongoError as exc:
                    logger.warning("读取模型文件以索引标签失败", exc_info=exc)
                    files = []
            else:
                files = []

        weight_file = select_weight_file(files)
        reference_names: list[object] = [model.get("name")]
        if weight_file:
            reference_names.append(weight_file.get("relative_path"))
        weight_profile = (
            self._read_weight_profile(dict(weight_file), reference_names)
            if weight_file
            else ModelTagProfile()
        )
        profile = build_model_metadata_profile(
            files,
            weight_profile,
            reference_names,
        )
        tags = profile.flat_tags()
        facets = profile.to_facets()
        parameter_count = profile.parameter_count

        set_metadata = getattr(self._repository, "set_model_metadata", None)
        if callable(set_metadata):
            try:
                updated = set_metadata(
                    str(model["id"]),
                    tags,
                    facets,
                    parameter_count,
                )
            except PyMongoError as exc:
                logger.warning("保存模型标签失败", exc_info=exc)
                return {
                    **model,
                    "tags": tags,
                    "facets": facets,
                    "parameter_count": parameter_count,
                }
            return updated or {
                **model,
                "tags": tags,
                "facets": facets,
                "parameter_count": parameter_count,
                "tags_indexed": True,
                "metadata_version": MODEL_METADATA_VERSION,
            }

        set_tags = getattr(self._repository, "set_model_tags", None)
        if callable(set_tags):
            try:
                updated = set_tags(str(model["id"]), tags)
            except PyMongoError as exc:
                logger.warning("保存模型标签失败", exc_info=exc)
                updated = None
            if updated:
                return {
                    **updated,
                    "facets": normalize_model_facets(
                        updated.get("facets") or facets
                    ),
                    "parameter_count": parameter_count,
                    "metadata_version": MODEL_METADATA_VERSION,
                }
        return {
            **model,
            "tags": tags,
            "facets": facets,
            "parameter_count": parameter_count,
            "tags_indexed": True,
            "metadata_version": MODEL_METADATA_VERSION,
        }

    def list_models(self) -> ModelListResponse:
        try:
            models = self._list_repository_resources()
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        indexed_models = [self._index_model_tags(model) for model in models]
        return self._list_response(indexed_models)

    def create_model(self, payload: CreateModelRequest) -> ModelResponse:
        source_folder = payload.source_folder or PurePosixPath(payload.name).name
        name_key = repo_id_key(payload.name)
        try:
            if self._get_repository_resource_by_name_key(name_key):
                raise ConflictError(f"仓库名称已存在：{payload.name}")
            model = self._create_repository_resource(
                payload.name,
                source_folder,
                self._storage.bucket,
            )
        except DuplicateKeyError as exc:
            raise ConflictError(f"仓库名称已存在：{payload.name}") from exc
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        return self._resource_response(model)

    def rename_model(
        self,
        model_id: str,
        payload: UpdateModelRequest,
    ) -> ModelResponse:
        name_key = repo_id_key(payload.name)
        try:
            model = self._get_repository_resource(model_id)
            if not model:
                raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")
            existing = self._get_repository_resource_by_name_key(name_key)
            if existing and existing["id"] != model_id:
                raise ConflictError(f"仓库名称已存在：{payload.name}")
            updated = self._rename_repository_resource(model_id, payload.name)
        except DuplicateKeyError as exc:
            raise ConflictError(f"仓库名称已存在：{payload.name}") from exc
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not updated:
            raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")
        return self._resource_response(updated)

    def get_model_details(self, model_id: str) -> ModelDetailsResponse:
        try:
            model = self._get_repository_resource(model_id)
            if not model:
                raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")
            files = self._list_repository_files(model_id)
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        model = self._index_model_tags(model, files or [])
        return self._details_response(model, files)

    def get_download_stream(
        self,
        model_id: str,
        relative_path: str,
        range_header: str | None = None,
    ) -> DownloadStream:
        normalized_path = self._normalize_path(relative_path)

        try:
            model = self._get_repository_resource(model_id)
            if not model:
                raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")
            file_record = self._get_repository_file(
                model_id,
                normalized_path,
            )
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not file_record:
            raise NotFoundError(f"{self.FILE_LABEL}不存在")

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
                raise NotFoundError(f"S3 中缺少对应{self.FILE_LABEL}") from exc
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
            model = self._get_repository_resource(model_id)
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not model:
            raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")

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
                self._fail_repository_resource(
                    model_id,
                    f"文件 {normalized_path} 写入 RustFS 失败",
                )
            except PyMongoError:
                pass
            raise self._storage_unavailable(exc) from exc

        try:
            updated_model = self._record_repository_file(
                model_id,
                normalized_path,
                object_key,
                size_bytes,
                resolved_content_type,
                etag,
            )
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        return self._upload_response(
            resource_id=model_id,
            relative_path=normalized_path,
            object_key=object_key,
            size_bytes=size_bytes,
            etag=etag,
            resource=updated_model,
        )

    @staticmethod
    def _storage_error_details(exc: ClientError) -> tuple[int | None, str]:
        status_code = exc.response.get("ResponseMetadata", {}).get(
            "HTTPStatusCode"
        )
        error_code = str(exc.response.get("Error", {}).get("Code", ""))
        return status_code, error_code

    @classmethod
    def _is_missing_s3_resource(cls, exc: ClientError) -> bool:
        status_code, error_code = cls._storage_error_details(exc)
        return status_code == 404 or error_code in {
            "404",
            "NoSuchKey",
            "NotFound",
            "NoSuchUpload",
        }

    def start_file_upload(
        self,
        model_id: str,
        payload: StartFileUploadRequest,
    ) -> StartFileUploadResponse:
        normalized_path = self._normalize_path(payload.relative_path)
        resolved_content_type = (
            (payload.content_type or "").strip()
            or mimetypes.guess_type(normalized_path)[0]
            or "application/octet-stream"
        )

        try:
            model = self._get_repository_resource(model_id)
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not model:
            raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")

        object_key = f"{model['prefix']}/{normalized_path}"
        try:
            upload = self._storage.create_direct_upload(
                object_key,
                resolved_content_type,
                payload.size_bytes,
            )
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc
        except (BotoCoreError, ClientError) as exc:
            raise self._storage_unavailable(exc) from exc

        upload_token = uuid4().hex
        try:
            self._repository.create_upload_session(
                upload_token=upload_token,
                model_id=model_id,
                relative_path=normalized_path,
                object_key=object_key,
                size_bytes=payload.size_bytes,
                content_type=resolved_content_type,
                mode=upload.mode,
                s3_upload_id=upload.s3_upload_id,
                part_size=upload.part_size,
                part_count=len(upload.parts),
            )
        except PyMongoError as exc:
            if upload.mode == "multipart" and upload.s3_upload_id:
                try:
                    self._storage.abort_multipart_upload(
                        object_key,
                        upload.s3_upload_id,
                    )
                except (BotoCoreError, ClientError):
                    pass
            raise self._mongo_unavailable(exc) from exc

        return StartFileUploadResponse(
            upload_token=upload_token,
            mode=upload.mode,
            relative_path=normalized_path,
            object_key=object_key,
            size_bytes=payload.size_bytes,
            content_type=resolved_content_type,
            url=upload.url,
            parts=[
                StartFileUploadPartResponse(
                    part_number=part.part_number,
                    size_bytes=part.size_bytes,
                    url=part.url,
                )
                for part in upload.parts
            ],
            expires_in=PRESIGN_EXPIRES_SECONDS,
        )

    def complete_file_upload(
        self,
        model_id: str,
        upload_token: str,
        payload: CompleteFileUploadRequest,
    ) -> UploadModelFileResponse:
        try:
            session = self._repository.get_upload_session(
                upload_token,
                model_id,
            )
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not session:
            raise NotFoundError("上传会话不存在或已失效")

        mode = str(session["mode"])
        object_key = str(session["object_key"])
        relative_path = str(session["relative_path"])
        expected_size = int(session["size_bytes"])
        content_type = str(session["content_type"])
        expected_part_count = int(session["part_count"])

        if mode == "single":
            if payload.parts:
                raise BadRequestError("单次上传不需要提交分片信息")
        elif mode == "multipart":
            if len(payload.parts) != expected_part_count:
                raise BadRequestError(
                    f"分片数量不完整：需要 {expected_part_count} 个，收到 {len(payload.parts)} 个"
                )
            ordered_parts = sorted(
                payload.parts,
                key=lambda part: part.part_number,
            )
            part_numbers = [part.part_number for part in ordered_parts]
            if part_numbers != list(range(1, expected_part_count + 1)):
                raise BadRequestError("分片编号不完整或存在重复")
            upload_id = str(session.get("s3_upload_id") or "")
            if not upload_id:
                raise BadRequestError("上传会话缺少分片上传标识")

            try:
                self._storage.complete_direct_upload(
                    object_key,
                    upload_id,
                    [
                        (part.part_number, part.etag)
                        for part in ordered_parts
                    ],
                )
            except ClientError as exc:
                _, error_code = self._storage_error_details(exc)
                if error_code in {
                    "InvalidPart",
                    "InvalidPartOrder",
                    "EntityTooSmall",
                    "MalformedXML",
                    "InvalidXML",
                }:
                    raise BadRequestError(
                        "RustFS 分片校验失败，请重新上传该文件"
                    ) from exc
                if not self._is_missing_s3_resource(exc):
                    raise self._storage_unavailable(exc) from exc
            except BotoCoreError as exc:
                raise self._storage_unavailable(exc) from exc
        else:
            raise BadRequestError("不支持的上传模式")

        try:
            head = self._storage.head_object(object_key)
        except ClientError as exc:
            if self._is_missing_s3_resource(exc):
                raise BadRequestError("RustFS 中未找到已上传文件") from exc
            raise self._storage_unavailable(exc) from exc
        except BotoCoreError as exc:
            raise self._storage_unavailable(exc) from exc

        raw_actual_size = head.get("ContentLength")
        if raw_actual_size is None:
            try:
                self._storage.delete_object(object_key)
            except (BotoCoreError, ClientError):
                pass
            raise BadRequestError("RustFS 未返回已上传文件大小")

        actual_size = int(raw_actual_size)
        if actual_size != expected_size:
            try:
                self._storage.delete_object(object_key)
            except (BotoCoreError, ClientError):
                pass
            raise BadRequestError(
                f"上传文件大小不一致：声明 {expected_size} 字节，实际 {actual_size} 字节"
            )

        etag = (
            str(head["ETag"])
            if head.get("ETag") is not None
            else None
        )
        try:
            updated_model = self._record_repository_file(
                model_id,
                relative_path,
                object_key,
                actual_size,
                content_type,
                etag,
            )
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not updated_model:
            try:
                self._storage.delete_object(object_key)
            except (BotoCoreError, ClientError):
                pass
            raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")

        try:
            self._repository.delete_upload_session(upload_token, model_id)
        except PyMongoError as exc:
            logger.warning("清理上传会话失败", exc_info=exc)

        return self._upload_response(
            resource_id=model_id,
            relative_path=relative_path,
            object_key=object_key,
            size_bytes=actual_size,
            etag=etag,
            resource=updated_model,
        )

    def abort_file_upload(self, model_id: str, upload_token: str) -> None:
        try:
            session = self._repository.get_upload_session(
                upload_token,
                model_id,
            )
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not session:
            return

        if session["mode"] == "multipart" and session.get("s3_upload_id"):
            try:
                self._storage.abort_multipart_upload(
                    str(session["object_key"]),
                    str(session["s3_upload_id"]),
                )
            except ClientError as exc:
                if not self._is_missing_s3_resource(exc):
                    raise self._storage_unavailable(exc) from exc
            except BotoCoreError as exc:
                raise self._storage_unavailable(exc) from exc

        try:
            self._repository.delete_upload_session(upload_token, model_id)
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

    def delete_model(
        self,
        model_id: str,
        payload: DeleteModelRequest,
    ) -> DeleteModelResponse:
        try:
            model = self._get_repository_resource(model_id)
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not model:
            raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")
        if repo_id_key(payload.confirm_name) != repo_id_key(str(model["name"])):
            raise BadRequestError(
                f"确认信息不匹配，请输入完整仓库 ID：{model['name']}"
            )

        try:
            deleted_objects = self._storage.delete_prefix(str(model["prefix"]))
        except (BotoCoreError, ClientError) as exc:
            raise self._storage_unavailable(exc) from exc

        try:
            deleted = self._delete_repository_resource(model_id)
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not deleted:
            raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")

        return self._delete_response(
            resource_id=model_id,
            name=str(model["name"]),
            deleted_objects=deleted_objects,
        )

    def complete_model(self, model_id: str) -> ModelResponse:
        try:
            model, has_files = self._complete_repository_resource(model_id)
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not model:
            raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")
        if not has_files:
            try:
                self._fail_repository_resource(
                    model_id,
                    f"{self.RESOURCE_LABEL}目录中没有可上传的文件",
                )
            except PyMongoError as exc:
                raise self._mongo_unavailable(exc) from exc
            raise BadRequestError(f"{self.RESOURCE_LABEL}目录中没有可上传的文件")

        indexed_model = self._index_model_tags(model)
        return self._resource_response(indexed_model)

    def fail_model(
        self,
        model_id: str,
        reason: str | None = None,
    ) -> ModelResponse:
        error_message = (reason or "").strip() or "浏览器端上传未完成"
        try:
            model = self._fail_repository_resource(
                model_id,
                error_message,
            )
        except PyMongoError as exc:
            raise self._mongo_unavailable(exc) from exc

        if not model:
            raise NotFoundError(f"{self.RESOURCE_LABEL}不存在")
        return self._resource_response(model)
