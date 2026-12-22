from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.errors import register_exception_handlers
from app.api.router import api_router
from app.api.routes.frontend import router as frontend_router
from app.core.config import PROJECT_ROOT, Settings, load_settings
from app.core.lifespan import lifespan
from app.repositories.model_repository import ModelRepository
from app.services.model_service import ModelService
from app.services.settings_service import SettingsService
from app.services.storage_service import StorageService
from app.storage.object_storage import ObjectStorage


def create_app(
    config: Settings | None = None,
    *,
    repository: ModelRepository | None = None,
    storage: ObjectStorage | None = None,
    settings_service: SettingsService | None = None,
    frontend_dist: Path | None = None,
) -> FastAPI:
    app_settings = config if config is not None else load_settings()
    app_repository = (
        repository if repository is not None else ModelRepository(app_settings)
    )
    app_storage = storage if storage is not None else ObjectStorage(app_settings)
    model_service = ModelService(app_repository, app_storage)
    storage_service = StorageService(app_repository, app_storage)
    app_settings_service = (
        settings_service
        if settings_service is not None
        else SettingsService(app_settings)
    )
    resolved_frontend_dist = (
        frontend_dist if frontend_dist is not None else PROJECT_ROOT / "ui" / "dist"
    )

    app = FastAPI(
        title="云斋 API",
        version="0.1.0",
        description="本地模型上传与 S3 私有仓管理",
        lifespan=lifespan,
    )
    app.state.settings = app_settings
    app.state.repository = app_repository
    app.state.storage = app_storage
    app.state.model_service = model_service
    app.state.storage_service = storage_service
    app.state.settings_service = app_settings_service
    app.state.frontend_dist = resolved_frontend_dist

    register_exception_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(app_settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)

    assets_dir = resolved_frontend_dist / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    app.include_router(frontend_router)

    return app


app = create_app()
