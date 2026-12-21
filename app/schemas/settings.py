from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class UpdateSettingsRequest(BaseModel):
    s3_endpoint_url: str = Field(min_length=1, max_length=500)
    s3_access_key: str = Field(min_length=1, max_length=500)
    s3_secret_key: str | None = Field(default=None, max_length=500)
    s3_bucket: str = Field(min_length=1, max_length=255)
    s3_region: str = Field(min_length=1, max_length=100)
    mongo_uri: str = Field(min_length=1, max_length=1000)
    mongo_db: str = Field(min_length=1, max_length=200)
    public_endpoint: str | None = Field(default=None, max_length=500)
    cors_origins: list[str] = Field(default_factory=list, max_length=50)

    @field_validator(
        "s3_endpoint_url",
        "s3_access_key",
        "s3_bucket",
        "s3_region",
        "mongo_uri",
        "mongo_db",
    )
    @classmethod
    def strip_required_fields(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("配置项不能为空")
        return normalized

    @field_validator("s3_secret_key", "public_endpoint")
    @classmethod
    def strip_optional_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("s3_endpoint_url")
    @classmethod
    def validate_s3_endpoint(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("S3 Endpoint 必须以 http:// 或 https:// 开头")
        return value

    @field_validator("mongo_uri")
    @classmethod
    def validate_mongo_uri(cls, value: str) -> str:
        if not value.startswith(("mongodb://", "mongodb+srv://")):
            raise ValueError("MongoDB URI 必须以 mongodb:// 或 mongodb+srv:// 开头")
        return value

    @field_validator("public_endpoint")
    @classmethod
    def validate_public_endpoint(cls, value: str | None) -> str | None:
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("公开访问地址必须以 http:// 或 https:// 开头")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, values: list[str]) -> list[str]:
        normalized: list[str] = []
        for value in values:
            origin = value.strip().rstrip("/")
            if not origin:
                continue
            if not origin.startswith(("http://", "https://")):
                raise ValueError("CORS Origin 必须以 http:// 或 https:// 开头")
            if origin not in normalized:
                normalized.append(origin)
        return normalized


class SettingsResponse(BaseModel):
    s3_endpoint_url: str
    s3_access_key: str
    s3_secret_key_configured: bool
    s3_bucket: str
    s3_region: str
    mongo_uri: str
    mongo_db: str
    public_endpoint: str
    cors_origins: list[str]
    restart_required: bool
