from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.dependencies import StorageServiceDep
from app.schemas.storage import StorageBrowseResponse

router = APIRouter(prefix="/storage", tags=["storage"])


@router.get("/objects", response_model=StorageBrowseResponse)
def list_storage_objects(
    service: StorageServiceDep,
    prefix: str = Query(default="", max_length=1000),
    page_size: int = Query(default=15, ge=1, le=1000),
    continuation_token: str | None = Query(default=None, max_length=2048),
) -> StorageBrowseResponse:
    return service.browse(
        prefix,
        page_size=page_size,
        continuation_token=continuation_token,
    )
