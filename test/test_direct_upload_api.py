from __future__ import annotations

from typing import Any

from botocore.stub import Stubber
import pytest

from app.core.config import Settings
from app.core.exceptions import BadRequestError, NotFoundError
from app.schemas.model import (
    CompleteFileUploadRequest,
    CompletedUploadPartRequest,
    DeleteModelRequest,
    StartFileUploadRequest,
)
from app.services.model_service import ModelService
from app.storage.object_storage import (
    PresignedUpload,
    PresignedUploadPart,
    ObjectStorage,
    calculate_upload_part_size,
)


def model_document(model_id: str = "model-1") -> dict[str, Any]:
    return {
        "id": model_id,
        "name": "Qwen/Qwen3.5-0.8B",
        "source_folder": "Qwen3.5-0.8B",
        "bucket": "yunzhai",
        "prefix": f"models/{model_id}",
        "status": "uploading",
        "file_count": 0,
        "size_bytes": 0,
        "error": None,
        "created_at": "2026-12-21T10:00:00+00:00",
        "updated_at": "2026-12-21T10:00:00+00:00",
    }


class FakeRepository:
    def __init__(self) -> None:
        self.model = model_document()
        self.sessions: dict[str, dict[str, Any]] = {}
        self.recorded: tuple[Any, ...] | None = None
        self.deleted_model_id: str | None = None

    def get_model(self, model_id: str) -> dict[str, Any] | None:
        return self.model if model_id == self.model["id"] else None

    def create_upload_session(self, **session: Any) -> None:
        upload_token = str(session["upload_token"])
        self.sessions[upload_token] = {
            "_id": upload_token,
            **session,
        }

    def get_upload_session(
        self,
        upload_token: str,
        model_id: str,
    ) -> dict[str, Any] | None:
        session = self.sessions.get(upload_token)
        if not session or session["model_id"] != model_id:
            return None
        result = dict(session)
        result["upload_token"] = result.pop("_id")
        return result

    def delete_upload_session(self, upload_token: str, model_id: str) -> bool:
        session = self.sessions.get(upload_token)
        if not session or session["model_id"] != model_id:
            return False
        del self.sessions[upload_token]
        return True

    def delete_model(self, model_id: str) -> bool:
        if model_id != self.model["id"]:
            return False
        self.deleted_model_id = model_id
        return True

    def record_file(
        self,
        model_id: str,
        relative_path: str,
        object_key: str,
        size_bytes: int,
        content_type: str,
        etag: str | None,
    ) -> dict[str, Any] | None:
        self.recorded = (
            model_id,
            relative_path,
            object_key,
            size_bytes,
            content_type,
            etag,
        )
        updated = dict(self.model)
        updated["file_count"] = 1
        updated["size_bytes"] = size_bytes
        return updated


class FakeStorage:
    bucket = "yunzhai"
    endpoint_url = "http://rustfs.test:9000"

    def __init__(self, upload: PresignedUpload | None = None) -> None:
        self.upload = upload or PresignedUpload(
            mode="single",
            url="http://rustfs.test/upload?signature=1",
            s3_upload_id=None,
            part_size=None,
            parts=(),
        )
        self.created_args: tuple[str, str, int] | None = None
        self.completed_args: tuple[Any, ...] | None = None
        self.aborted_args: tuple[str, str] | None = None
        self.deleted_keys: list[str] = []
        self.deleted_prefix: str | None = None
        self.head_response: dict[str, Any] = {
            "ContentLength": 10,
            "ETag": "\"final-etag\"",
        }

    def create_direct_upload(
        self,
        object_key: str,
        content_type: str,
        size_bytes: int,
    ) -> PresignedUpload:
        self.created_args = (object_key, content_type, size_bytes)
        return self.upload

    def complete_direct_upload(
        self,
        object_key: str,
        upload_id: str,
        parts: list[tuple[int, str]],
    ) -> None:
        self.completed_args = (object_key, upload_id, parts)

    def abort_multipart_upload(self, object_key: str, upload_id: str) -> None:
        self.aborted_args = (object_key, upload_id)

    def head_object(self, object_key: str) -> dict[str, Any]:
        assert object_key.startswith("models/model-1/")
        return self.head_response

    def delete_object(self, object_key: str) -> None:
        self.deleted_keys.append(object_key)

    def delete_prefix(self, prefix: str) -> int:
        self.deleted_prefix = prefix
        return 15


def test_start_file_upload_creates_single_presigned_session() -> None:
    repository = FakeRepository()
    storage = FakeStorage()
    service = ModelService(repository, storage)

    response = service.start_file_upload(
        "model-1",
        StartFileUploadRequest(
            relative_path="nested/weights.bin",
            size_bytes=100,
            content_type=None,
        ),
    )

    assert response.mode == "single"
    assert response.url == "http://rustfs.test/upload?signature=1"
    assert response.object_key == "models/model-1/nested/weights.bin"
    assert response.content_type == "application/octet-stream"
    assert response.parts == []
    assert storage.created_args == (
        "models/model-1/nested/weights.bin",
        "application/octet-stream",
        100,
    )
    session = repository.sessions[response.upload_token]
    assert session["mode"] == "single"
    assert session["part_count"] == 0
    assert session["object_key"] == response.object_key


def test_start_file_upload_returns_multipart_grants_and_session() -> None:
    upload = PresignedUpload(
        mode="multipart",
        url=None,
        s3_upload_id="s3-upload-1",
        part_size=6,
        parts=(
            PresignedUploadPart(1, 6, "http://rustfs.test/part-1"),
            PresignedUploadPart(2, 4, "http://rustfs.test/part-2"),
        ),
    )
    repository = FakeRepository()
    storage = FakeStorage(upload)
    service = ModelService(repository, storage)

    response = service.start_file_upload(
        "model-1",
        StartFileUploadRequest(
            relative_path="weights.bin",
            size_bytes=10,
            content_type="application/octet-stream",
        ),
    )

    assert response.mode == "multipart"
    assert response.url is None
    assert [(part.part_number, part.size_bytes) for part in response.parts] == [
        (1, 6),
        (2, 4),
    ]
    session = repository.sessions[response.upload_token]
    assert session["s3_upload_id"] == "s3-upload-1"
    assert session["part_size"] == 6
    assert session["part_count"] == 2


def test_complete_file_upload_completes_parts_and_records_file() -> None:
    upload = PresignedUpload(
        mode="multipart",
        url=None,
        s3_upload_id="s3-upload-1",
        part_size=6,
        parts=(
            PresignedUploadPart(1, 6, "http://rustfs.test/part-1"),
            PresignedUploadPart(2, 4, "http://rustfs.test/part-2"),
        ),
    )
    repository = FakeRepository()
    storage = FakeStorage(upload)
    service = ModelService(repository, storage)
    start = service.start_file_upload(
        "model-1",
        StartFileUploadRequest(
            relative_path="weights.bin",
            size_bytes=10,
            content_type="application/octet-stream",
        ),
    )

    response = service.complete_file_upload(
        "model-1",
        start.upload_token,
        CompleteFileUploadRequest(
            parts=[
                CompletedUploadPartRequest(part_number=1, etag="\"etag-1\""),
                CompletedUploadPartRequest(part_number=2, etag="\"etag-2\""),
            ]
        ),
    )

    assert storage.completed_args == (
        "models/model-1/weights.bin",
        "s3-upload-1",
        [(1, "\"etag-1\""), (2, "\"etag-2\"")],
    )
    assert repository.recorded == (
        "model-1",
        "weights.bin",
        "models/model-1/weights.bin",
        10,
        "application/octet-stream",
        "\"final-etag\"",
    )
    assert response.size_bytes == 10
    assert response.model is not None
    assert response.model.file_count == 1
    assert start.upload_token not in repository.sessions


def test_complete_file_upload_rejects_incomplete_parts() -> None:
    upload = PresignedUpload(
        mode="multipart",
        url=None,
        s3_upload_id="s3-upload-1",
        part_size=6,
        parts=(
            PresignedUploadPart(1, 6, "http://rustfs.test/part-1"),
            PresignedUploadPart(2, 4, "http://rustfs.test/part-2"),
        ),
    )
    repository = FakeRepository()
    storage = FakeStorage(upload)
    service = ModelService(repository, storage)
    start = service.start_file_upload(
        "model-1",
        StartFileUploadRequest(
            relative_path="weights.bin",
            size_bytes=10,
            content_type="application/octet-stream",
        ),
    )

    with pytest.raises(BadRequestError, match="分片数量不完整"):
        service.complete_file_upload(
            "model-1",
            start.upload_token,
            CompleteFileUploadRequest(
                parts=[
                    CompletedUploadPartRequest(part_number=1, etag="\"etag-1\""),
                ]
            ),
        )

    assert storage.completed_args is None


def test_complete_file_upload_rejects_size_mismatch_and_cleans_object() -> None:
    repository = FakeRepository()
    storage = FakeStorage()
    storage.head_response = {"ContentLength": 9, "ETag": "\"final-etag\""}
    service = ModelService(repository, storage)
    start = service.start_file_upload(
        "model-1",
        StartFileUploadRequest(
            relative_path="weights.bin",
            size_bytes=10,
            content_type="application/octet-stream",
        ),
    )

    with pytest.raises(BadRequestError, match="文件大小不一致"):
        service.complete_file_upload(
            "model-1",
            start.upload_token,
            CompleteFileUploadRequest(),
        )

    assert storage.deleted_keys == ["models/model-1/weights.bin"]
    assert repository.recorded is None


def test_abort_file_upload_aborts_multipart_and_removes_session() -> None:
    upload = PresignedUpload(
        mode="multipart",
        url=None,
        s3_upload_id="s3-upload-1",
        part_size=6,
        parts=(
            PresignedUploadPart(1, 6, "http://rustfs.test/part-1"),
            PresignedUploadPart(2, 4, "http://rustfs.test/part-2"),
        ),
    )
    repository = FakeRepository()
    storage = FakeStorage(upload)
    service = ModelService(repository, storage)
    start = service.start_file_upload(
        "model-1",
        StartFileUploadRequest(
            relative_path="weights.bin",
            size_bytes=10,
            content_type="application/octet-stream",
        ),
    )

    service.abort_file_upload("model-1", start.upload_token)

    assert storage.aborted_args == (
        "models/model-1/weights.bin",
        "s3-upload-1",
    )
    assert start.upload_token not in repository.sessions


def test_complete_file_upload_rejects_unknown_session() -> None:
    service = ModelService(FakeRepository(), FakeStorage())

    with pytest.raises(NotFoundError, match="上传会话"):
        service.complete_file_upload(
            "model-1",
            "missing-token",
            CompleteFileUploadRequest(),
        )


def test_delete_model_deletes_rustfs_prefix_and_metadata() -> None:
    repository = FakeRepository()
    storage = FakeStorage()
    service = ModelService(repository, storage)

    response = service.delete_model(
        "model-1",
        DeleteModelRequest(confirm_name="Qwen/Qwen3.5-0.8B"),
    )

    assert response.id == "model-1"
    assert response.name == "Qwen/Qwen3.5-0.8B"
    assert response.deleted_objects == 15
    assert storage.deleted_prefix == "models/model-1"
    assert repository.deleted_model_id == "model-1"


def test_delete_model_rejects_mismatched_confirmation() -> None:
    repository = FakeRepository()
    storage = FakeStorage()
    service = ModelService(repository, storage)

    with pytest.raises(BadRequestError, match="确认信息不匹配"):
        service.delete_model(
            "model-1",
            DeleteModelRequest(confirm_name="Qwen3.5-0.8B"),
        )

    assert storage.deleted_prefix is None
    assert repository.deleted_model_id is None


@pytest.mark.parametrize(
    ("size_bytes", "expected"),
    [
        (64 * 1024 * 1024, None),
        (64 * 1024 * 1024 + 1, 64 * 1024 * 1024),
        (16 * 1024**3, 64 * 1024 * 1024),
    ],
)
def test_calculate_upload_part_size(size_bytes: int, expected: int | None) -> None:
    assert calculate_upload_part_size(size_bytes) == expected


def test_object_storage_presigns_multipart_upload() -> None:
    settings = Settings(
        mongo_uri="mongodb://127.0.0.1:27017/",
        mongo_db="yunzhai-test",
        public_endpoint=None,
        s3_endpoint_url="http://rustfs.test:9000",
        s3_access_key="access",
        s3_secret_key="secret",
        s3_bucket="yunzhai",
        s3_region="us-east-1",
        cors_origins=("http://localhost:5173",),
    )
    storage = ObjectStorage(settings)
    with Stubber(storage._client) as stubber:
        stubber.add_response(
            "head_bucket",
            {"ResponseMetadata": {"HTTPStatusCode": 200}},
            {"Bucket": "yunzhai"},
        )
        stubber.add_response(
            "create_multipart_upload",
            {"UploadId": "upload-1"},
            {
                "Bucket": "yunzhai",
                "Key": "models/model-1/weights.bin",
                "ContentType": "application/octet-stream",
            },
        )

        upload = storage.create_direct_upload(
            "models/model-1/weights.bin",
            "application/octet-stream",
            70 * 1024 * 1024,
        )

    assert upload.mode == "multipart"
    assert upload.s3_upload_id == "upload-1"
    assert upload.part_size == 64 * 1024 * 1024
    assert [(part.part_number, part.size_bytes) for part in upload.parts] == [
        (1, 64 * 1024 * 1024),
        (2, 6 * 1024 * 1024),
    ]
    assert all("uploadId=upload-1" in part.url for part in upload.parts)
    assert all("X-Amz-Signature=" in part.url for part in upload.parts)
    storage.close()


def test_object_storage_deletes_prefix_and_aborts_multipart_uploads() -> None:
    settings = Settings(
        mongo_uri="mongodb://127.0.0.1:27017/",
        mongo_db="yunzhai-test",
        public_endpoint=None,
        s3_endpoint_url="http://rustfs.test:9000",
        s3_access_key="access",
        s3_secret_key="secret",
        s3_bucket="yunzhai",
        s3_region="us-east-1",
        cors_origins=("http://localhost:5173",),
    )
    storage = ObjectStorage(settings)
    with Stubber(storage._client) as stubber:
        stubber.add_response(
            "head_bucket",
            {"ResponseMetadata": {"HTTPStatusCode": 200}},
            {"Bucket": "yunzhai"},
        )
        stubber.add_response(
            "list_objects_v2",
            {
                "IsTruncated": False,
                "Contents": [
                    {"Key": "models/model-1/config.json", "Size": 2},
                    {"Key": "models/model-1/weights.bin", "Size": 10},
                ],
            },
            {"Bucket": "yunzhai", "Prefix": "models/model-1/"},
        )
        stubber.add_response(
            "list_multipart_uploads",
            {
                "IsTruncated": False,
                "Uploads": [
                    {
                        "Key": "models/model-1/partial.bin",
                        "UploadId": "upload-1",
                    }
                ],
            },
            {"Bucket": "yunzhai", "Prefix": "models/model-1/"},
        )
        stubber.add_response(
            "abort_multipart_upload",
            {"ResponseMetadata": {"HTTPStatusCode": 204}},
            {
                "Bucket": "yunzhai",
                "Key": "models/model-1/partial.bin",
                "UploadId": "upload-1",
            },
        )
        stubber.add_response(
            "delete_objects",
            {
                "Deleted": [
                    {"Key": "models/model-1/config.json"},
                    {"Key": "models/model-1/weights.bin"},
                ]
            },
            {
                "Bucket": "yunzhai",
                "Delete": {
                    "Objects": [
                        {"Key": "models/model-1/config.json"},
                        {"Key": "models/model-1/weights.bin"},
                    ],
                    "Quiet": False,
                },
            },
        )

        deleted = storage.delete_prefix("models/model-1")

    assert deleted == 2
    storage.close()
