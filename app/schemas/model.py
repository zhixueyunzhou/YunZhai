from __future__ import annotations

from typing import Literal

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


class ModelFacetsResponse(BaseModel):
    tasks: list[str] = Field(default_factory=list)
    architectures: list[str] = Field(default_factory=list)
    parameter_sizes: list[str] = Field(default_factory=list)
    quantizations: list[str] = Field(default_factory=list)
    formats: list[str] = Field(default_factory=list)
    libraries: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    licenses: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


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
    tags: list[str] = Field(default_factory=list)
    facets: ModelFacetsResponse = Field(default_factory=ModelFacetsResponse)
    parameter_count: int | None = None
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


class StartFileUploadRequest(BaseModel):
    relative_path: str = Field(min_length=1, max_length=1000)
    size_bytes: int = Field(ge=0, le=5 * 1024**4)
    content_type: str | None = Field(default=None, max_length=255)


class StartFileUploadPartResponse(BaseModel):
    part_number: int = Field(ge=1)
    size_bytes: int = Field(ge=1)
    url: str


class StartFileUploadResponse(BaseModel):
    upload_token: str
    mode: Literal["single", "multipart"]
    relative_path: str
    object_key: str
    size_bytes: int
    content_type: str
    url: str | None = None
    parts: list[StartFileUploadPartResponse] = Field(default_factory=list)
    expires_in: int


class CompletedUploadPartRequest(BaseModel):
    part_number: int = Field(ge=1, le=10_000)
    etag: str = Field(min_length=1, max_length=512)


class CompleteFileUploadRequest(BaseModel):
    parts: list[CompletedUploadPartRequest] = Field(
        default_factory=list,
        max_length=10_000,
    )


class DeleteModelRequest(BaseModel):
    confirm_name: str = Field(min_length=1, max_length=200)


class DeleteModelResponse(BaseModel):
    id: str
    name: str
    deleted_objects: int


class UploadModelFileResponse(BaseModel):
    model_id: str
    relative_path: str
    object_key: str
    size_bytes: int
    etag: str | None
    model: ModelResponse | None
