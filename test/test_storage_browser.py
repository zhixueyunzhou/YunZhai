from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest
from botocore.stub import Stubber

from app.core.config import Settings
from app.core.exceptions import BadRequestError
from app.repositories.model_repository import serialize_file
from app.services.storage_service import StorageService
from app.storage.object_storage import ObjectStorage


MODEL = {
    "id": "model-1",
    "name": "Qwen/Qwen3.5-0.8B",
    "prefix": "models/model-1",
    "file_count": 3,
    "size_bytes": 1000,
    "updated_at": "2026-12-21T10:00:00+00:00",
}

FILE_RECORDS = [
    serialize_file(
        {
            "relative_path": "config.json",
            "object_key": "models/model-1/config.json",
            "size_bytes": 200,
            "content_type": "application/json",
            "etag": "\"config-etag\"",
            "uploaded_at": datetime(
                2026,
                12,
                20,
                8,
                0,
                tzinfo=timezone.utc,
            ),
        }
    ),
    serialize_file(
        {
            "relative_path": "weights/model.safetensors",
            "object_key": "models/model-1/weights/model.safetensors",
            "size_bytes": 800,
            "content_type": "application/octet-stream",
            "etag": "\"weights-etag\"",
            "uploaded_at": datetime(
                2026,
                12,
                21,
                9,
                0,
                tzinfo=timezone.utc,
            ),
        }
    ),
]


class FakeRepository:
    def list_models(self) -> list[dict[str, Any]]:
        return [dict(MODEL)]

    def get_model_files(self, model_id: str) -> list[dict[str, Any]]:
        assert model_id == "model-1"
        return [dict(record) for record in FILE_RECORDS]


class FakeStorage:
    bucket = "yunzhai"

    def __init__(self) -> None:
        self.requests: list[tuple[str, str, int, str | None]] = []

    def list_objects(
        self,
        prefix: str = "",
        delimiter: str = "/",
        max_keys: int = 1000,
        continuation_token: str | None = None,
    ) -> dict[str, Any]:
        self.requests.append(
            (prefix, delimiter, max_keys, continuation_token)
        )
        if prefix == "models/":
            return {
                "CommonPrefixes": [
                    {"Prefix": "models/model-1/"},
                    {"Prefix": "models/orphan-2/"},
                ],
                "Contents": [],
                "IsTruncated": False,
            }
        if prefix == "models/model-1/":
            return {
                "CommonPrefixes": [{"Prefix": "models/model-1/weights/"}],
                "Contents": [
                    {
                        "Key": "models/model-1/config.json",
                        "Size": 200,
                        "ETag": "\"config-etag\"",
                        "LastModified": datetime(
                            2026,
                            12,
                            22,
                            8,
                            30,
                            tzinfo=timezone.utc,
                        ),
                        "StorageClass": "STANDARD",
                    }
                ],
                "IsTruncated": False,
            }
        if prefix == "models/model-1/weights/" and continuation_token:
            return {
                "CommonPrefixes": [],
                "Contents": [
                    {
                        "Key": "models/model-1/weights/shard-2.safetensors",
                        "Size": 400,
                        "ETag": "\"shard-etag\"",
                        "LastModified": datetime(
                            2026,
                            12,
                            22,
                            9,
                            0,
                            tzinfo=timezone.utc,
                        ),
                        "StorageClass": "STANDARD",
                    }
                ],
                "IsTruncated": False,
            }
        return {
            "CommonPrefixes": [],
            "Contents": [],
            "IsTruncated": True,
            "NextContinuationToken": "next-page-token",
        }


def test_browse_models_maps_model_folders_to_repository_names() -> None:
    storage = FakeStorage()
    service = StorageService(FakeRepository(), storage)

    response = service.browse("models")

    assert storage.requests == [("models/", "/", 15, None)]
    assert response.bucket == "yunzhai"
    assert response.prefix == "models/"
    assert [folder.name for folder in response.folders] == [
        "orphan-2",
        "Qwen/Qwen3.5-0.8B",
    ]
    model_folder = response.folders[1]
    assert model_folder.prefix == "models/model-1/"
    assert model_folder.model_id == "model-1"
    assert model_folder.model_name == "Qwen/Qwen3.5-0.8B"
    assert model_folder.file_count == 3
    assert model_folder.size_bytes == 1000
    assert model_folder.updated_at == "2026-12-21T10:00:00+00:00"
    assert response.folders[0].model_id is None
    assert response.folders[0].file_count is None


def test_browse_model_prefix_returns_folder_stats_and_file_metadata() -> None:
    storage = FakeStorage()
    service = StorageService(FakeRepository(), storage)

    response = service.browse("models/model-1")

    assert storage.requests == [("models/model-1/", "/", 15, None)]
    assert len(response.folders) == 1
    folder = response.folders[0]
    assert folder.name == "weights"
    assert folder.prefix == "models/model-1/weights/"
    assert folder.model_id == "model-1"
    assert folder.file_count == 1
    assert folder.size_bytes == 800
    assert folder.updated_at == "2026-12-21T09:00:00+00:00"

    assert len(response.files) == 1
    file = response.files[0]
    assert file.name == "config.json"
    assert file.key == "models/model-1/config.json"
    assert file.size_bytes == 200
    assert file.content_type == "application/json"
    assert file.etag == "\"config-etag\""
    assert file.last_modified == "2026-12-22T08:30:00+00:00"
    assert file.storage_class == "STANDARD"
    assert file.model_id == "model-1"
    assert file.model_name == "Qwen/Qwen3.5-0.8B"
    assert file.relative_path == "config.json"


def test_browse_database_prefix_maps_database_ownership() -> None:
    database = {
        "id": "db-1",
        "name": "mysql/prod-backup",
        "prefix": "databases/db-1",
        "file_count": 1,
        "size_bytes": 10,
        "updated_at": "2026-12-21T10:00:00+00:00",
    }
    file_record = serialize_file(
        {
            "relative_path": "backup.sql",
            "object_key": "databases/db-1/backup.sql",
            "size_bytes": 10,
            "content_type": "application/sql",
            "etag": "\"db-etag\"",
            "uploaded_at": datetime(
                2026,
                12,
                21,
                10,
                0,
                tzinfo=timezone.utc,
            ),
        }
    )

    class DatabaseRepository:
        def list_databases(self) -> list[dict[str, Any]]:
            return [dict(database)]

        def get_database_files(
            self,
            database_id: str,
        ) -> list[dict[str, Any]]:
            assert database_id == "db-1"
            return [dict(file_record)]

    class DatabaseStorage(FakeStorage):
        def list_objects(
            self,
            prefix: str = "",
            delimiter: str = "/",
            max_keys: int = 1000,
            continuation_token: str | None = None,
        ) -> dict[str, Any]:
            assert prefix == "databases/"
            return {
                "CommonPrefixes": [{"Prefix": "databases/db-1/"}],
                "Contents": [],
                "IsTruncated": False,
            }

    service = StorageService(
        FakeRepository(),
        DatabaseStorage(),
        DatabaseRepository(),
    )
    response = service.browse("databases")

    assert len(response.folders) == 1
    folder = response.folders[0]
    assert folder.name == "mysql/prod-backup"
    assert folder.resource_type == "database"
    assert folder.database_id == "db-1"
    assert folder.database_name == "mysql/prod-backup"
    assert folder.model_id is None
    assert folder.file_count == 1
    assert folder.size_bytes == 10


def test_browse_returns_continuation_token_and_forwards_page_request() -> None:
    storage = FakeStorage()
    service = StorageService(FakeRepository(), storage)

    first_page = service.browse("models/model-1/weights", page_size=20)

    assert storage.requests[-1] == (
        "models/model-1/weights/",
        "/",
        20,
        None,
    )
    assert first_page.page_size == 20
    assert first_page.truncated is True
    assert first_page.next_continuation_token == "next-page-token"

    second_page = service.browse(
        "models/model-1/weights",
        page_size=20,
        continuation_token="next-page-token",
    )

    assert storage.requests[-1] == (
        "models/model-1/weights/",
        "/",
        20,
        "next-page-token",
    )
    assert second_page.truncated is False
    assert second_page.next_continuation_token is None
    assert second_page.files[0].name == "shard-2.safetensors"


def test_browse_rejects_parent_traversal_prefix() -> None:
    service = StorageService(FakeRepository(), FakeStorage())

    with pytest.raises(BadRequestError) as exc_info:
        service.browse("models/../secret")

    assert exc_info.value.detail == "存储桶路径不合法"


def test_browse_rejects_invalid_page_size() -> None:
    service = StorageService(FakeRepository(), FakeStorage())

    with pytest.raises(BadRequestError) as exc_info:
        service.browse("models/", page_size=0)

    assert exc_info.value.detail == "每页数量需在 1 到 1000 之间"


def test_object_storage_lists_one_bucket_directory_level() -> None:
    settings = Settings(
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
    storage = ObjectStorage(settings)

    with Stubber(storage._client) as stubber:
        stubber.add_response(
            "head_bucket",
            {},
            {"Bucket": "yunzhai"},
        )
        stubber.add_response(
            "list_objects_v2",
            {
                "CommonPrefixes": [{"Prefix": "models/model-1/"}],
                "IsTruncated": False,
            },
            {
                "Bucket": "yunzhai",
                "Prefix": "models/",
                "Delimiter": "/",
                "MaxKeys": 25,
                "ContinuationToken": "token-1",
            },
        )

        response = storage.list_objects(
            "models/",
            max_keys=25,
            continuation_token="token-1",
        )

    storage.close()
    assert response["CommonPrefixes"] == [{"Prefix": "models/model-1/"}]
