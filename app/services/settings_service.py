from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from threading import Lock

from botocore.exceptions import BotoCoreError, ClientError
from pymongo.errors import PyMongoError

from app.core.config import (
    Settings,
    read_env_settings,
    write_env_settings,
)
from app.core.exceptions import (
    BadRequestError,
    ConfigWriteError,
)
from app.repositories.model_repository import ModelRepository
from app.schemas.settings import SettingsResponse, UpdateSettingsRequest
from app.storage.object_storage import ObjectStorage

logger = logging.getLogger("yunzhai")


def serialize_settings(
    config: Settings,
    *,
    restart_required: bool = False,
) -> SettingsResponse:
    return SettingsResponse(
        s3_endpoint_url=config.s3_endpoint_url,
        s3_access_key=config.s3_access_key,
        s3_secret_key_configured=bool(config.s3_secret_key),
        s3_bucket=config.s3_bucket,
        s3_region=config.s3_region,
        mongo_uri=config.mongo_uri,
        mongo_db=config.mongo_db,
        public_endpoint=config.public_endpoint or "",
        cors_origins=list(config.cors_origins),
        restart_required=restart_required,
    )


def build_updated_settings(
    current: Settings,
    payload: UpdateSettingsRequest,
) -> Settings:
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


class SettingsService:
    def __init__(
        self,
        current_settings: Settings,
        *,
        read_settings: Callable[[], Settings] = read_env_settings,
        write_settings: Callable[[Settings], None] = write_env_settings,
        repository_factory: Callable[[Settings], ModelRepository] = ModelRepository,
        storage_factory: Callable[[Settings], ObjectStorage] = ObjectStorage,
    ) -> None:
        self._current_settings = current_settings
        self._read_settings = read_settings
        self._write_settings = write_settings
        self._repository_factory = repository_factory
        self._storage_factory = storage_factory
        self._lock = Lock()

    @property
    def current_settings(self) -> Settings:
        return self._current_settings

    def get_settings(self) -> SettingsResponse:
        saved = self._read_settings()
        return serialize_settings(
            saved,
            restart_required=saved != self._current_settings,
        )

    def update_settings(
        self,
        payload: UpdateSettingsRequest,
    ) -> SettingsResponse:
        with self._lock:
            saved = self._read_settings()
            candidate = build_updated_settings(saved, payload)
            self._verify_connections(candidate)

            try:
                self._write_settings(candidate)
            except OSError as exc:
                raise ConfigWriteError() from exc

            return serialize_settings(
                candidate,
                restart_required=candidate != self._current_settings,
            )

    def _verify_connections(self, candidate: Settings) -> None:
        new_repository = self._repository_factory(candidate)
        try:
            new_repository.initialize()
        except PyMongoError as exc:
            new_repository.close()
            logger.warning(
                "新 MongoDB 配置连接失败: %s",
                type(exc).__name__,
            )
            raise BadRequestError(
                "MongoDB 连接验证失败，配置未保存"
            ) from exc

        new_storage: ObjectStorage | None = None
        try:
            new_storage = self._storage_factory(candidate)
            new_storage.ensure_bucket()
        except (BotoCoreError, ClientError) as exc:
            logger.warning(
                "新 RustFS 配置连接失败: %s",
                type(exc).__name__,
            )
            raise BadRequestError(
                "RustFS 连接验证失败，配置未保存"
            ) from exc
        finally:
            try:
                if new_storage is not None:
                    new_storage.close()
            finally:
                new_repository.close()
