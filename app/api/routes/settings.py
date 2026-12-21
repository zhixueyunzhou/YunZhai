from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import SettingsServiceDep
from app.schemas.settings import SettingsResponse, UpdateSettingsRequest

router = APIRouter(tags=["settings"])


@router.get("/settings", response_model=SettingsResponse)
def get_settings(
    service: SettingsServiceDep,
) -> SettingsResponse:
    return service.get_settings()


@router.put("/settings", response_model=SettingsResponse)
def update_settings(
    payload: UpdateSettingsRequest,
    service: SettingsServiceDep,
) -> SettingsResponse:
    return service.update_settings(payload)
