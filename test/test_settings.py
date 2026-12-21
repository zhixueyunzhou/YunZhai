from __future__ import annotations

import asyncio
import stat
from dataclasses import replace
from pathlib import Path

from dotenv import dotenv_values
import pytest
from pydantic import ValidationError

import app.config as config_module
import app.main as main_module


def test_write_env_settings_updates_env_atomically(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "# keep this comment\nOTHER_SETTING=keep\nMONGO_DB=old-db\n",
        encoding="utf-8",
    )
    candidate = replace(
        config_module.load_settings(),
        s3_endpoint_url="http://192.168.31.200:9000",
        s3_access_key="new-access-key",
        s3_secret_key="new-secret-key",
        s3_bucket="models",
        mongo_uri="mongodb://192.168.31.201:27017/",
        mongo_db="models",
        public_endpoint="http://192.168.31.200:8000",
        cors_origins=("http://localhost:5173",),
    )

    config_module.write_env_settings(candidate, env_path)
    values = dotenv_values(env_path)
    contents = env_path.read_text(encoding="utf-8")

    assert stat.S_IMODE(env_path.stat().st_mode) == 0o600
    assert "OTHER_SETTING=keep" in contents
    assert "# keep this comment" in contents
    assert values["S3_ENDPOINT_URL"] == "http://192.168.31.200:9000"
    assert values["S3_ACCESS_KEY"] == "new-access-key"
    assert values["S3_SECRET_KEY"] == "new-secret-key"
    assert values["S3_BUCKET"] == "models"
    assert values["MONGO_URI"] == "mongodb://192.168.31.201:27017/"
    assert values["MONGO_DB"] == "models"
    assert values["YUNZHAI_PUBLIC_ENDPOINT"] == "http://192.168.31.200:8000"
    assert values["CORS_ORIGINS"] == "http://localhost:5173"

    monkeypatch.setattr(config_module, "ENV_FILE", env_path)
    reloaded = config_module.read_env_settings()
    assert reloaded.mongo_db == "models"
    assert reloaded.s3_bucket == "models"
    assert reloaded.s3_secret_key == "new-secret-key"


def test_blank_secret_keeps_saved_secret() -> None:
    current = replace(
        config_module.load_settings(),
        s3_secret_key="existing-secret",
    )
    payload = main_module.UpdateSettingsRequest(
        s3_endpoint_url="http://192.168.31.200:9000",
        s3_access_key="new-access-key",
        s3_secret_key="",
        s3_bucket="models",
        s3_region="us-east-1",
        mongo_uri="mongodb://192.168.31.201:27017/",
        mongo_db="models",
        public_endpoint="",
        cors_origins=["http://localhost:5173"],
    )

    updated = main_module.build_updated_settings(current, payload)

    assert updated.s3_secret_key == "existing-secret"
    assert updated.public_endpoint is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("s3_endpoint_url", "192.168.31.200:9000"),
        ("mongo_uri", "http://192.168.31.201:27017/"),
        ("public_endpoint", "192.168.31.200:8000"),
        ("cors_origins", ["192.168.31.200:8000"]),
    ],
)
def test_settings_request_validates_addresses(field: str, value: object) -> None:
    payload = {
        "s3_endpoint_url": "http://192.168.31.200:9000",
        "s3_access_key": "access-key",
        "s3_secret_key": None,
        "s3_bucket": "yunzhai",
        "s3_region": "us-east-1",
        "mongo_uri": "mongodb://192.168.31.201:27017/",
        "mongo_db": "yunzhai",
        "public_endpoint": "http://192.168.31.200:8000",
        "cors_origins": ["http://localhost:5173"],
    }
    payload[field] = value

    with pytest.raises(ValidationError):
        main_module.UpdateSettingsRequest(**payload)


def test_update_settings_validates_then_writes_env_without_hot_swap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    current = replace(
        config_module.load_settings(),
        s3_secret_key="original-secret",
        mongo_db="old-db",
        s3_bucket="old-bucket",
    )
    events: list[str] = []
    written = []

    class FakeRepository:
        def __init__(self, config) -> None:
            self.config = config

        def initialize(self) -> None:
            events.append("mongo-verify")

        def close(self) -> None:
            events.append("mongo-close")

    class FakeStorage:
        def __init__(self, config) -> None:
            self.config = config

        def ensure_bucket(self) -> None:
            events.append("s3-verify")

        def close(self) -> None:
            events.append("s3-close")

    monkeypatch.setattr(main_module, "settings", current)
    monkeypatch.setattr(main_module, "settings_lock", asyncio.Lock())
    monkeypatch.setattr(main_module, "ModelRepository", FakeRepository)
    monkeypatch.setattr(main_module, "ObjectStorage", FakeStorage)
    monkeypatch.setattr(main_module, "read_env_settings", lambda: current)
    monkeypatch.setattr(
        main_module,
        "write_env_settings",
        lambda config: written.append(config),
    )

    payload = main_module.UpdateSettingsRequest(
        s3_endpoint_url="http://192.168.31.200:9000",
        s3_access_key="new-key",
        s3_secret_key=None,
        s3_bucket="new-bucket",
        s3_region="us-east-1",
        mongo_uri="mongodb://192.168.31.201:27017/",
        mongo_db="new-db",
        public_endpoint="http://192.168.31.200:8000",
        cors_origins=["http://localhost:5173"],
    )
    result = asyncio.run(main_module.update_settings(payload))

    assert events == ["mongo-verify", "s3-verify", "s3-close", "mongo-close"]
    assert written[0].mongo_db == "new-db"
    assert written[0].s3_bucket == "new-bucket"
    assert written[0].s3_secret_key == "original-secret"
    assert result["restart_required"] is True
    assert "s3_secret_key" not in result
    assert main_module.settings.mongo_db == "old-db"
    assert main_module.settings.s3_bucket == "old-bucket"


def test_restart_endpoint_schedules_process_restart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    monkeypatch.setattr(
        main_module,
        "schedule_service_restart",
        lambda: events.append("restart"),
    )

    result = asyncio.run(main_module.restart_service())

    assert result == {"restarting": True}
    assert events == ["restart"]

