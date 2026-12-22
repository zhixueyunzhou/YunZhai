from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings
from app.repositories.model_repository import ModelRepository
from app.services.database_service import DatabaseService
from app.services.model_service import ModelService
from app.services.settings_service import SettingsService
from app.services.storage_service import StorageService
from app.storage.object_storage import ObjectStorage


async def get_settings(request: Request) -> Settings:
    return request.app.state.settings


async def get_repository(request: Request) -> ModelRepository:
    return request.app.state.repository


async def get_storage(request: Request) -> ObjectStorage:
    return request.app.state.storage


async def get_model_service(request: Request) -> ModelService:
    return request.app.state.model_service


async def get_database_service(request: Request) -> DatabaseService:
    return request.app.state.database_service


async def get_settings_service(request: Request) -> SettingsService:
    return request.app.state.settings_service


async def get_storage_service(request: Request) -> StorageService:
    return request.app.state.storage_service


SettingsDep = Annotated[Settings, Depends(get_settings)]
RepositoryDep = Annotated[ModelRepository, Depends(get_repository)]
StorageDep = Annotated[ObjectStorage, Depends(get_storage)]
ModelServiceDep = Annotated[ModelService, Depends(get_model_service)]
DatabaseServiceDep = Annotated[DatabaseService, Depends(get_database_service)]
SettingsServiceDep = Annotated[SettingsService, Depends(get_settings_service)]
StorageServiceDep = Annotated[StorageService, Depends(get_storage_service)]
