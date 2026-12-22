from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
from pymongo.errors import PyMongoError

from app.core.exceptions import BadRequestError, StorageUnavailableError
from app.repositories.model_repository import ModelRepository
from app.schemas.storage import (
    StorageBrowseResponse,
    StorageFolderResponse,
    StorageObjectResponse,
)
from app.storage.object_storage import ObjectStorage

logger = logging.getLogger("yunzhai")

DEFAULT_PAGE_SIZE = 15
MAX_PAGE_SIZE = 1000


def _prefix_with_slash(value: object) -> str:
    normalized = str(value or "").replace("\\", "/").strip("/")
    return f"{normalized}/" if normalized else ""


class StorageService:
    def __init__(
        self,
        repository: ModelRepository,
        storage: ObjectStorage,
    ) -> None:
        self._repository = repository
        self._storage = storage

    @staticmethod
    def _normalize_prefix(value: str | None) -> str:
        normalized = (value or "").replace("\\", "/").strip("/")
        segments: list[str] = []

        for segment in normalized.split("/"):
            if segment in {"", "."}:
                continue
            if segment == ".." or "\x00" in segment:
                raise BadRequestError("存储桶路径不合法")
            segments.append(segment)

        result = "/".join(segments)
        if len(result) > 1000:
            raise BadRequestError("存储桶路径过长")
        return f"{result}/" if result else ""

    @staticmethod
    def _isoformat(value: Any) -> str | None:
        if isinstance(value, datetime):
            timestamp = value
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            return timestamp.astimezone(timezone.utc).isoformat()
        if isinstance(value, str) and value:
            return value
        return None

    @staticmethod
    def _latest_timestamp(values: list[str | None]) -> str | None:
        latest: str | None = None
        latest_time: float | None = None
        for value in values:
            if not value:
                continue
            try:
                timestamp = datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                ).timestamp()
            except ValueError:
                timestamp = -1
            if latest_time is None or timestamp > latest_time:
                latest = value
                latest_time = timestamp
        return latest

    def _list_models(self) -> list[dict[str, Any]]:
        try:
            return self._repository.list_models()
        except PyMongoError as exc:
            logger.warning("读取模型列表失败，将仅按 S3 对象展示", exc_info=exc)
            return []

    def browse(
        self,
        prefix: str | None = None,
        page_size: int = DEFAULT_PAGE_SIZE,
        continuation_token: str | None = None,
    ) -> StorageBrowseResponse:
        normalized_prefix = self._normalize_prefix(prefix)
        if page_size < 1 or page_size > MAX_PAGE_SIZE:
            raise BadRequestError("每页数量需在 1 到 1000 之间")
        normalized_continuation = (
            continuation_token.strip() if continuation_token else None
        )

        try:
            raw = self._storage.list_objects(
                prefix=normalized_prefix,
                delimiter="/",
                max_keys=page_size,
                continuation_token=normalized_continuation,
            )
        except (BotoCoreError, ClientError) as exc:
            logger.error("列举 RustFS 对象失败", exc_info=exc)
            raise StorageUnavailableError() from exc

        models = self._list_models()
        models_by_prefix = {
            _prefix_with_slash(model.get("prefix")): model
            for model in models
            if model.get("prefix")
        }
        model_prefixes = sorted(
            (
                (_prefix_with_slash(model.get("prefix")), model)
                for model in models
                if model.get("prefix")
            ),
            key=lambda item: len(item[0]),
            reverse=True,
        )
        model_files_cache: dict[str, dict[str, dict[str, Any]]] = {}

        def model_for_key(key: str) -> dict[str, Any] | None:
            for model_prefix, model in model_prefixes:
                if key.startswith(model_prefix):
                    return model
            return None

        def files_for_model(model_id: str) -> dict[str, dict[str, Any]]:
            if model_id not in model_files_cache:
                try:
                    records = self._repository.get_model_files(model_id) or []
                except PyMongoError as exc:
                    logger.warning(
                        "读取模型文件元数据失败: %s",
                        model_id,
                        exc_info=exc,
                    )
                    records = []
                model_files_cache[model_id] = {
                    str(record.get("object_key") or ""): record
                    for record in records
                    if record.get("object_key")
                }
            return model_files_cache[model_id]

        folders: list[StorageFolderResponse] = []
        seen_folders: set[str] = set()
        for item in raw.get("CommonPrefixes", []):
            folder_prefix = str(item.get("Prefix") or "")
            if not folder_prefix or folder_prefix == normalized_prefix:
                continue
            if folder_prefix in seen_folders:
                continue
            seen_folders.add(folder_prefix)

            exact_model = models_by_prefix.get(folder_prefix)
            owner = exact_model or model_for_key(folder_prefix)
            if exact_model:
                folder_name = str(exact_model.get("name") or "").strip()
            else:
                folder_name = folder_prefix.rstrip("/").rsplit("/", 1)[-1]
            if not folder_name:
                folder_name = folder_prefix.rstrip("/").rsplit("/", 1)[-1]

            file_count: int | None = None
            size_bytes: int | None = None
            updated_at: str | None = None

            if exact_model:
                file_count = int(exact_model.get("file_count") or 0)
                size_bytes = int(exact_model.get("size_bytes") or 0)
                updated_at = self._isoformat(exact_model.get("updated_at"))
            elif owner:
                matched_files = [
                    record
                    for key, record in files_for_model(str(owner["id"])).items()
                    if key.startswith(folder_prefix)
                ]
                file_count = len(matched_files)
                size_bytes = sum(
                    int(record.get("size_bytes") or 0)
                    for record in matched_files
                )
                updated_at = self._latest_timestamp(
                    [
                        self._isoformat(record.get("uploaded_at"))
                        for record in matched_files
                    ]
                )

            folders.append(
                StorageFolderResponse(
                    name=folder_name,
                    prefix=folder_prefix,
                    model_id=str(owner["id"]) if owner else None,
                    model_name=(
                        str(owner.get("name") or "") or None
                        if owner
                        else None
                    ),
                    file_count=file_count,
                    size_bytes=size_bytes,
                    updated_at=updated_at,
                )
            )

        folders.sort(key=lambda folder: folder.name.casefold())

        files: list[StorageObjectResponse] = []
        seen_keys: set[str] = set()
        for item in raw.get("Contents", []):
            key = str(item.get("Key") or "")
            if (
                not key
                or key == normalized_prefix
                or key.endswith("/")
                or key in seen_keys
            ):
                continue
            seen_keys.add(key)

            owner = model_for_key(key)
            record: dict[str, Any] | None = None
            relative_path: str | None = None
            if owner:
                record = files_for_model(str(owner["id"])).get(key)
                owner_prefix = _prefix_with_slash(owner.get("prefix"))
                if owner_prefix and key.startswith(owner_prefix):
                    relative_path = key[len(owner_prefix) :]

            size_value = item.get("Size")
            if size_value is None and record:
                size_value = record.get("size_bytes")
            etag_value = item.get("ETag")
            if etag_value is None and record:
                etag_value = record.get("etag")
            last_modified = self._isoformat(item.get("LastModified"))
            if not last_modified and record:
                last_modified = self._isoformat(record.get("uploaded_at"))

            files.append(
                StorageObjectResponse(
                    name=key.rsplit("/", 1)[-1],
                    key=key,
                    size_bytes=int(size_value or 0),
                    content_type=(
                        str(record.get("content_type") or "") or None
                        if record
                        else None
                    ),
                    etag=str(etag_value) if etag_value is not None else None,
                    last_modified=last_modified,
                    storage_class=(
                        str(item.get("StorageClass") or "") or "STANDARD"
                    ),
                    model_id=str(owner["id"]) if owner else None,
                    model_name=(
                        str(owner.get("name") or "") or None
                        if owner
                        else None
                    ),
                    relative_path=relative_path,
                )
            )

        files.sort(key=lambda file: file.name.casefold())

        return StorageBrowseResponse(
            bucket=self._storage.bucket,
            prefix=normalized_prefix,
            folders=folders,
            files=files,
            truncated=bool(raw.get("IsTruncated", False)),
            page_size=page_size,
            next_continuation_token=(
                str(raw["NextContinuationToken"])
                if raw.get("IsTruncated")
                and raw.get("NextContinuationToken") is not None
                else None
            ),
        )
