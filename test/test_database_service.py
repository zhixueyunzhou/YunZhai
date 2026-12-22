from __future__ import annotations

from typing import Any

import pytest

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.schemas.database import (
    CompleteFileUploadRequest,
    CreateDatabaseRequest,
    DeleteDatabaseRequest,
    StartFileUploadRequest,
)
from app.services.database_service import DatabaseService
from app.storage.object_storage import PresignedUpload


def database_document(
    *,
    database_id: str = "db-1",
    name: str = "mysql/prod-backup",
    status: str = "ready",
) -> dict[str, Any]:
    return {
        "id": database_id,
        "name": name,
        "source_folder": name.rsplit("/", 1)[-1],
        "bucket": "yunzhai",
        "prefix": f"databases/{database_id}",
        "status": status,
        "file_count": 1,
        "size_bytes": 10,
        "error": None,
        "created_at": "2026-12-21T10:00:00+00:00",
        "updated_at": "2026-12-21T10:00:00+00:00",
    }


class FakeDatabaseRepository:
    def __init__(self) -> None:
        self.database = database_document()
        self.sessions: dict[str, dict[str, Any]] = {}
        self.deleted_id: str | None = None
        self.created: tuple[str, str, str] | None = None

    def list_databases(self) -> list[dict[str, Any]]:
        return [dict(self.database)]

    def get_database(self, database_id: str) -> dict[str, Any] | None:
        return dict(self.database) if database_id == self.database["id"] else None

    def get_database_by_name_key(self, name_key: str) -> dict[str, Any] | None:
        if name_key == "mysql/prod-backup":
            return dict(self.database)
        return None

    def create_database(
        self,
        name: str,
        source_folder: str,
        bucket: str,
    ) -> dict[str, Any]:
        self.created = (name, source_folder, bucket)
        return database_document(name=name, status="uploading")

    def rename_database(
        self,
        database_id: str,
        name: str,
    ) -> dict[str, Any] | None:
        if database_id != self.database["id"]:
            return None
        updated = dict(self.database)
        updated["name"] = name
        self.database = updated
        return dict(updated)

    def get_database_files(self, database_id: str) -> list[dict[str, Any]] | None:
        if database_id != self.database["id"]:
            return None
        return [
            {
                "relative_path": "backup.sql",
                "object_key": "databases/db-1/backup.sql",
                "size_bytes": 10,
                "content_type": "application/sql",
                "etag": "\"etag\"",
                "uploaded_at": "2026-12-21T10:00:00+00:00",
            }
        ]

    def get_database_file(
        self,
        database_id: str,
        relative_path: str,
    ) -> dict[str, Any] | None:
        files = self.get_database_files(database_id) or []
        return next(
            (item for item in files if item["relative_path"] == relative_path),
            None,
        )

    def create_upload_session(self, **session: Any) -> None:
        upload_token = str(session["upload_token"])
        self.sessions[upload_token] = {"_id": upload_token, **session}

    def get_upload_session(
        self,
        upload_token: str,
        database_id: str,
    ) -> dict[str, Any] | None:
        session = self.sessions.get(upload_token)
        if not session or session["model_id"] != database_id:
            return None
        result = dict(session)
        result["upload_token"] = result.pop("_id")
        return result

    def delete_upload_session(self, upload_token: str, database_id: str) -> bool:
        session = self.sessions.get(upload_token)
        if not session or session["model_id"] != database_id:
            return False
        del self.sessions[upload_token]
        return True

    def record_file(
        self,
        database_id: str,
        relative_path: str,
        object_key: str,
        size_bytes: int,
        content_type: str,
        etag: str | None,
    ) -> dict[str, Any] | None:
        updated = dict(self.database)
        updated["file_count"] = 2
        updated["size_bytes"] += size_bytes
        return updated

    def delete_database(self, database_id: str) -> bool:
        if database_id != self.database["id"]:
            return False
        self.deleted_id = database_id
        return True

    def complete_database(
        self,
        database_id: str,
    ) -> tuple[dict[str, Any] | None, bool]:
        if database_id != self.database["id"]:
            return None, False
        updated = dict(self.database)
        updated["status"] = "ready"
        self.database = updated
        return dict(updated), True

    def fail_database(
        self,
        database_id: str,
        error: str,
    ) -> dict[str, Any] | None:
        if database_id != self.database["id"]:
            return None
        updated = dict(self.database)
        updated["status"] = "failed"
        updated["error"] = error
        self.database = updated
        return dict(updated)


class FakeStorage:
    bucket = "yunzhai"

    def __init__(self) -> None:
        self.upload = PresignedUpload(
            mode="single",
            url="http://rustfs.test/upload?signature=1",
            s3_upload_id=None,
            part_size=None,
            parts=(),
        )
        self.created_args: tuple[str, str, int] | None = None
        self.deleted_prefix: str | None = None

    def create_direct_upload(
        self,
        object_key: str,
        content_type: str,
        size_bytes: int,
    ) -> PresignedUpload:
        self.created_args = (object_key, content_type, size_bytes)
        return self.upload

    def head_object(self, object_key: str) -> dict[str, Any]:
        assert object_key == "databases/db-1/backup.sql"
        return {"ContentLength": 10, "ETag": "\"etag\""}

    def delete_prefix(self, prefix: str) -> int:
        self.deleted_prefix = prefix
        return 3


def test_database_service_lists_without_model_metadata() -> None:
    response = DatabaseService(
        FakeDatabaseRepository(),
        FakeStorage(),
    ).list_databases()

    assert response.total == 1
    assert response.total_bytes == 10
    assert response.items[0].prefix == "databases/db-1"
    assert not hasattr(response.items[0], "tags")


def test_database_service_rejects_duplicate_repository_name() -> None:
    repository = FakeDatabaseRepository()
    service = DatabaseService(repository, FakeStorage())

    with pytest.raises(ConflictError, match="仓库名称已存在"):
        service.create_database(
            CreateDatabaseRequest(name="mysql/prod-backup")
        )

    assert repository.created is None


def test_database_upload_uses_database_prefix_and_response_shape() -> None:
    repository = FakeDatabaseRepository()
    storage = FakeStorage()
    service = DatabaseService(repository, storage)

    start = service.start_file_upload(
        "db-1",
        StartFileUploadRequest(
            relative_path="backup.sql",
            size_bytes=10,
            content_type="application/sql",
        ),
    )

    assert storage.created_args == (
        "databases/db-1/backup.sql",
        "application/sql",
        10,
    )
    assert start.object_key == "databases/db-1/backup.sql"

    completed = service.complete_file_upload(
        "db-1",
        start.upload_token,
        CompleteFileUploadRequest(),
    )

    assert completed.database_id == "db-1"
    assert completed.database is not None
    assert completed.database.prefix == "databases/db-1"
    assert not hasattr(completed, "model_id")


def test_database_delete_validates_confirmation_and_prefix() -> None:
    repository = FakeDatabaseRepository()
    storage = FakeStorage()
    service = DatabaseService(repository, storage)

    with pytest.raises(BadRequestError, match="确认信息不匹配"):
        service.delete_database(
            "db-1",
            DeleteDatabaseRequest(confirm_name="prod-backup"),
        )

    response = service.delete_database(
        "db-1",
        DeleteDatabaseRequest(confirm_name="mysql/prod-backup"),
    )
    assert response.deleted_objects == 3
    assert storage.deleted_prefix == "databases/db-1"
    assert repository.deleted_id == "db-1"


def test_database_download_uses_database_labels() -> None:
    service = DatabaseService(FakeDatabaseRepository(), FakeStorage())

    with pytest.raises(NotFoundError, match="数据库不存在"):
        service.get_download_stream("missing", "backup.sql")
