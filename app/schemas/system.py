from __future__ import annotations

from pydantic import BaseModel


class HealthStatus(BaseModel):
    ok: bool


class StorageHealthStatus(HealthStatus):
    bucket: str
    endpoint: str


class HealthResponse(BaseModel):
    status: str
    mongo: HealthStatus
    s3: StorageHealthStatus


class RuntimeResponse(BaseModel):
    public_endpoint: str


class RestartResponse(BaseModel):
    restarting: bool
