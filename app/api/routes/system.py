from __future__ import annotations

import logging

from fastapi import APIRouter, Request, status

from app.api.dependencies import (
    RepositoryDep,
    SettingsDep,
    StorageDep,
)
from app.schemas.system import (
    HealthResponse,
    HealthStatus,
    RestartResponse,
    RuntimeResponse,
    StorageHealthStatus,
)
from app.services.system_service import schedule_service_restart
from app.utils.runtime import resolve_public_endpoint

logger = logging.getLogger("yunzhai")

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def health(
    repository: RepositoryDep,
    storage: StorageDep,
) -> HealthResponse:
    mongo_ok = True
    s3_ok = True

    try:
        repository.ping()
    except Exception as exc:
        logger.warning("MongoDB 健康检查失败: %s", type(exc).__name__)
        mongo_ok = False

    try:
        storage.ping()
    except Exception as exc:
        logger.warning("RustFS 健康检查失败: %s", type(exc).__name__)
        s3_ok = False

    return HealthResponse(
        status="ok" if mongo_ok and s3_ok else "degraded",
        mongo=HealthStatus(ok=mongo_ok),
        s3=StorageHealthStatus(
            ok=s3_ok,
            bucket=storage.bucket,
            endpoint=storage.endpoint_url,
        ),
    )


@router.get("/runtime", response_model=RuntimeResponse)
def runtime(
    request: Request,
    config: SettingsDep,
) -> RuntimeResponse:
    forwarded_proto = (
        request.headers.get("x-forwarded-proto", "")
        .split(",", 1)[0]
        .strip()
    )
    scheme = forwarded_proto or request.url.scheme
    request_host = request.headers.get("host") or request.url.netloc
    return RuntimeResponse(
        public_endpoint=resolve_public_endpoint(
            configured_endpoint=config.public_endpoint,
            request_host=request_host,
            scheme=scheme,
        )
    )


@router.post(
    "/system/restart",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=RestartResponse,
)
def restart_service(
    repository: RepositoryDep,
    storage: StorageDep,
) -> RestartResponse:
    schedule_service_restart(repository, storage)
    return RestartResponse(restarting=True)
