from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import models, settings, system

api_router = APIRouter(prefix="/api")
api_router.include_router(system.router)
api_router.include_router(settings.router)
api_router.include_router(models.router)
