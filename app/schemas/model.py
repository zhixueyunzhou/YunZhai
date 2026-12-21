from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.utils.model_identity import normalize_repo_id


class CreateModelRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    source_folder: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return normalize_repo_id(value)

    @field_validator("source_folder")
    @classmethod
    def normalize_folder(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class UpdateModelRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return normalize_repo_id(value)


class ModelResponse(BaseModel):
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


class ModelFileResponse(BaseModel):
    relative_path: str
    object_key: str
    size_bytes: int
    content_type: str | None
    etag: str | None
    uploaded_at: str | None


class ModelListResponse(BaseModel):
    items: list[ModelResponse]
    total: int
    total_bytes: int


class ModelDetailsResponse(ModelResponse):
    files: list[ModelFileResponse] = Field(default_factory=list)


class UploadModelFileResponse(BaseModel):
    model_id: str
    relative_path: str
    object_key: str
    size_bytes: int
    etag: str | None
    model: ModelResponse | None
