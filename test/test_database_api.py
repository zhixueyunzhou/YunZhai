from __future__ import annotations

from typing import Any

from app.api.routes.databases import (
    create_database,
    list_databases,
    start_file_upload,
)
from app.schemas.database import (
    CreateDatabaseRequest,
    StartDatabaseFileUploadRequest,
    StartDatabaseFileUploadResponse,
)
from app.services.database_service import DatabaseService
from app.storage.object_storage import PresignedUpload


def database_document(
    *,
    database_id: str = "db-1",
    name: str = "mysql/prod-backup",
) -> dict[str, Any]:
    return {
        "id": database_id,
        "name": name,
        "source_folder": name.rsplit("/", 1)[-1],
        "bucket": "yunzhai",
        "prefix": f"databases/{database_id}",
        "status": "uploading",
        "file_count": 0,
        "size_bytes": 0,
        "error": None,
        "created_at": "2026-12-21T10:00:00+00:00",
        "updated_at": "2026-12-21T10:00:00+00:00",
    }


class FakeDatabaseRepository:
    def __init__(self) -> None:
        self.database = database_document(name="other/database")
        self.sessions: dict[str, dict[str, Any]] = {}

    def list_databases(self) -> list[dict[str, Any]]:
        return [dict(self.database)]

    def get_database_by_name_key(self, name_key: str) -> dict[str, Any] | None:
        if name_key == self.database["name"].casefold():
            return dict(self.database)
        return None

    def create_database(
        self,
        name: str,
        source_folder: str,
        bucket: str,
    ) -> dict[str, Any]:
        self.database = database_document(name=name)
        return dict(self.database)

    def get_database(self, database_id: str) -> dict[str, Any] | None:
        return dict(self.database) if database_id == self.database["id"] else None

    def create_upload_session(self, **session: Any) -> None:
        upload_token = str(session["upload_token"])
        self.sessions[upload_token] = {"_id": upload_token, **session}


class FakeStorage:
    bucket = "yunzhai"

    def create_direct_upload(
        self,
        object_key: str,
        content_type: str,
        size_bytes: int,
    ) -> PresignedUpload:
        assert object_key == "databases/db-1/backup.sql"
        assert content_type == "application/sql"
        assert size_bytes == 10
        return PresignedUpload(
            mode="single",
            url="http://rustfs.test/upload?signature=1",
            s3_upload_id=None,
            part_size=None,
            parts=(),
        )


def test_database_routes_create_list_and_start_upload() -> None:
    repository = FakeDatabaseRepository()
    service = DatabaseService(repository, FakeStorage())

    created = create_database(
        CreateDatabaseRequest(name=r"mysql\prod-backup"),
        service,
    )
    assert created.name == "mysql/prod-backup"
    assert created.prefix == "databases/db-1"
    assert not hasattr(created, "tags")

    listed = list_databases(service)
    assert listed.total == 1
    assert listed.items[0].name == "mysql/prod-backup"

    started = start_file_upload(
        "db-1",
        StartDatabaseFileUploadRequest(
            relative_path="backup.sql",
            size_bytes=10,
            content_type="application/sql",
        ),
        service,
    )
    validated = StartDatabaseFileUploadResponse.model_validate(started.model_dump())
    assert validated.object_key == "databases/db-1/backup.sql"
    assert validated.url == "http://rustfs.test/upload?signature=1"
