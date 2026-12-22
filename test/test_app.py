from __future__ import annotations

import asyncio
import json
from pathlib import Path

from app.core.config import Settings
from app.core.exceptions import AppError, NotFoundError
from app.main import create_app


TEST_SETTINGS = Settings(
    mongo_uri="mongodb://127.0.0.1:27017/",
    mongo_db="yunzhai-test",
    public_endpoint=None,
    s3_endpoint_url="http://127.0.0.1:9000",
    s3_access_key="access-key",
    s3_secret_key="secret-key",
    s3_bucket="yunzhai",
    s3_region="us-east-1",
    cors_origins=("http://localhost:5173",),
)


def test_create_app_registers_expected_routes(tmp_path: Path) -> None:
    app = create_app(
        TEST_SETTINGS,
        repository=object(),
        storage=object(),
        frontend_dist=tmp_path,
    )

    paths = set(app.openapi()["paths"])

    assert {
        "/api/health",
        "/api/runtime",
        "/api/settings",
        "/api/system/restart",
        "/api/storage/objects",
        "/api/models",
        "/api/models/{model_id}",
        "/api/models/{model_id}/files",
        "/api/models/{model_id}/files/{relative_path}",
        "/api/models/{model_id}/file-uploads",
        "/api/models/{model_id}/file-uploads/{upload_token}/complete",
        "/api/models/{model_id}/file-uploads/{upload_token}",
        "/api/models/{model_id}/complete",
        "/api/models/{model_id}/fail",
        "/api/databases",
        "/api/databases/{database_id}",
        "/api/databases/{database_id}/files",
        "/api/databases/{database_id}/files/{relative_path}",
        "/api/databases/{database_id}/file-uploads",
        "/api/databases/{database_id}/file-uploads/{upload_token}/complete",
        "/api/databases/{database_id}/file-uploads/{upload_token}",
        "/api/databases/{database_id}/complete",
        "/api/databases/{database_id}/fail",
    }.issubset(paths)
    assert "delete" in app.openapi()["paths"]["/api/models/{model_id}"]
    assert "delete" in app.openapi()["paths"]["/api/databases/{database_id}"]


def test_app_error_handler_returns_json_detail(tmp_path: Path) -> None:
    app = create_app(
        TEST_SETTINGS,
        repository=object(),
        storage=object(),
        frontend_dist=tmp_path,
    )
    handler = app.exception_handlers[AppError]

    response = asyncio.run(handler(None, NotFoundError("模型不存在")))

    assert response.status_code == 404
    assert json.loads(response.body) == {"detail": "模型不存在"}
