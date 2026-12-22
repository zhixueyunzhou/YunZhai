from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import models, settings, storage, system

api_router = APIRouter(prefix="/api")
api_router.include_router(system.router)
api_router.include_router(settings.router)
api_router.include_router(models.router)
api_router.include_router(storage.router)
