from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class StorageFolderResponse(BaseModel):
    name: str
    prefix: str
    resource_type: Literal["model", "database"] | None = None
    model_id: str | None = None
    model_name: str | None = None
    database_id: str | None = None
    database_name: str | None = None
    file_count: int | None = None
    size_bytes: int | None = None
    updated_at: str | None = None


class StorageObjectResponse(BaseModel):
    name: str
    key: str
    size_bytes: int
    content_type: str | None = None
    etag: str | None = None
    last_modified: str | None = None
    storage_class: str | None = None
    resource_type: Literal["model", "database"] | None = None
    model_id: str | None = None
    model_name: str | None = None
    database_id: str | None = None
    database_name: str | None = None
    relative_path: str | None = None


class StorageBrowseResponse(BaseModel):
    bucket: str
    prefix: str
    folders: list[StorageFolderResponse] = Field(default_factory=list)
    files: list[StorageObjectResponse] = Field(default_factory=list)
    truncated: bool = False
    page_size: int = 15
    next_continuation_token: str | None = None
