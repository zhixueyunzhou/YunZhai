from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"缺少环境变量 {name}，请参考 .env.example 配置 .env")
    return value


@dataclass(frozen=True, slots=True)
class Settings:
    mongo_uri: str
    mongo_db: str
    s3_endpoint_url: str
    s3_access_key: str
    s3_secret_key: str
    s3_bucket: str
    s3_region: str
    cors_origins: tuple[str, ...]


def load_settings() -> Settings:
    cors_origins = tuple(
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    )

    return Settings(
        mongo_uri=_required_env("MONGO_URI"),
        mongo_db=os.getenv("MONGO_DB", "yunzhai").strip() or "yunzhai",
        s3_endpoint_url=_required_env("S3_ENDPOINT_URL"),
        s3_access_key=_required_env("S3_ACCESS_KEY"),
        s3_secret_key=_required_env("S3_SECRET_KEY"),
        s3_bucket=_required_env("S3_BUCKET"),
        s3_region=os.getenv("S3_REGION", "us-east-1").strip() or "us-east-1",
        cors_origins=cors_origins,
    )


settings = load_settings()

