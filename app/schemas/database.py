from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.model import (
    CompleteFileUploadRequest,
    CreateModelRequest,
    DeleteModelRequest,
    StartFileUploadRequest,
    StartFileUploadResponse,
    UpdateModelRequest,
)


class CreateDatabaseRequest(CreateModelRequest):
    pass


class UpdateDatabaseRequest(UpdateModelRequest):
    pass


class DatabaseResponse(BaseModel):
    id: str
    name: str
    source_folder: str
    bucket: str
    prefix: str
    status: str
    file_count: int
    size_bytes: int
    error: str | None
    created_at: str | None
    updated_at: str | None


class DatabaseFileResponse(BaseModel):
    relative_path: str
    object_key: str
    size_bytes: int
    content_type: str | None
    etag: str | None
    uploaded_at: str | None


class DatabaseListResponse(BaseModel):
    items: list[DatabaseResponse]
    total: int
    total_bytes: int


class DatabaseDetailsResponse(DatabaseResponse):
    files: list[DatabaseFileResponse] = Field(default_factory=list)


class DeleteDatabaseRequest(DeleteModelRequest):
    pass


class DeleteDatabaseResponse(BaseModel):
    id: str
    name: str
    deleted_objects: int


class UploadDatabaseFileResponse(BaseModel):
    database_id: str
    relative_path: str
    object_key: str
    size_bytes: int
    etag: str | None
    database: DatabaseResponse | None


class StartDatabaseFileUploadRequest(StartFileUploadRequest):
    pass


class StartDatabaseFileUploadResponse(StartFileUploadResponse):
    pass


class CompleteDatabaseFileUploadRequest(CompleteFileUploadRequest):
    pass
