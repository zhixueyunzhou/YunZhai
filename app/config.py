from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import dotenv_values, load_dotenv, set_key

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = Path(os.getenv("YUNZHAI_ENV_FILE", PROJECT_ROOT / ".env"))
load_dotenv(ENV_FILE, override=True)


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"缺少环境变量 {name}，请参考 .env.example 配置 .env")
    return value


@dataclass(frozen=True, slots=True)
class Settings:
    mongo_uri: str
    mongo_db: str
    public_endpoint: str | None
    s3_endpoint_url: str
    s3_access_key: str
    s3_secret_key: str
    s3_bucket: str
    s3_region: str
    cors_origins: tuple[str, ...]


def _settings_from_getter(getter: Any) -> Settings:
    cors_origins = tuple(
        origin.strip()
        for origin in getter(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    )

    return Settings(
        mongo_uri=getter("MONGO_URI", "").strip()
        or _required_env("MONGO_URI"),
        mongo_db=getter("MONGO_DB", "yunzhai").strip() or "yunzhai",
        public_endpoint=getter("YUNZHAI_PUBLIC_ENDPOINT", "").strip() or None,
        s3_endpoint_url=getter("S3_ENDPOINT_URL", "").strip()
        or _required_env("S3_ENDPOINT_URL"),
        s3_access_key=getter("S3_ACCESS_KEY", "").strip()
        or _required_env("S3_ACCESS_KEY"),
        s3_secret_key=getter("S3_SECRET_KEY", "")
        or _required_env("S3_SECRET_KEY"),
        s3_bucket=getter("S3_BUCKET", "").strip() or _required_env("S3_BUCKET"),
        s3_region=getter("S3_REGION", "us-east-1").strip() or "us-east-1",
        cors_origins=cors_origins,
    )


def load_settings() -> Settings:
    return _settings_from_getter(
        lambda name, default="": os.getenv(name, default) or ""
    )


def read_env_settings() -> Settings:
    file_values = dotenv_values(ENV_FILE) if ENV_FILE.is_file() else {}
    return _settings_from_getter(
        lambda name, default="": (
            str(file_values[name])
            if name in file_values and file_values[name] is not None
            else os.getenv(name, default) or ""
        )
    )


def settings_to_env(config: Settings) -> dict[str, str]:
    return {
        "MONGO_URI": config.mongo_uri,
        "MONGO_DB": config.mongo_db,
        "YUNZHAI_PUBLIC_ENDPOINT": config.public_endpoint or "",
        "S3_ENDPOINT_URL": config.s3_endpoint_url,
        "S3_ACCESS_KEY": config.s3_access_key,
        "S3_SECRET_KEY": config.s3_secret_key,
        "S3_BUCKET": config.s3_bucket,
        "S3_REGION": config.s3_region,
        "CORS_ORIGINS": ",".join(config.cors_origins),
    }


def write_env_settings(config: Settings, env_path: Path | None = None) -> None:
    target = env_path or ENV_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.tmp")
    temporary.write_bytes(target.read_bytes() if target.exists() else b"")

    try:
        for key, value in settings_to_env(config).items():
            set_key(str(temporary), key, value, quote_mode="always")
        os.chmod(temporary, 0o600)
        temporary.replace(target)
    finally:
        if temporary.exists():
            temporary.unlink()


settings = load_settings()

