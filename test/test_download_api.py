from __future__ import annotations

import io

from botocore.exceptions import ClientError
import pytest

from app.api.routes.models import download_model_file
from app.core.exceptions import (
    BadRequestError,
    NotFoundError,
    RangeNotSatisfiableError,
)
from app.repositories.model_repository import serialize_file, serialize_model
from app.services.model_service import ModelService


MODEL_DOC = {
    "_id": "model-1",
    "name": "demo-model",
    "source_folder": "demo-model",
    "bucket": "yunzhai",
    "prefix": "models/model-1",
    "status": "ready",
    "file_count": 1,
    "size_bytes": 11,
    "error": None,
}

FILE_DOC = {
    "relative_path": "nested/weights.bin",
    "object_key": "models/model-1/nested/weights.bin",
    "size_bytes": 11,
    "content_type": "application/octet-stream",
    "etag": "\"etag-value\"",
}


class FakeRepository:
    def get_model(self, model_id: str):
        if model_id != "model-1":
            return None
        return serialize_model(MODEL_DOC)

    def get_model_file(self, model_id: str, relative_path: str):
        if model_id != "model-1" or relative_path != "nested/weights.bin":
            return None
        return serialize_file(FILE_DOC)


class FakeStorage:
    bucket = "yunzhai"
    endpoint_url = "http://127.0.0.1:9000"

    def __init__(self) -> None:
        self.received_range: str | None = None
        self.missing = False
        self.invalid_range = False

    def get_object(self, object_key: str, byte_range: str | None = None):
        self.received_range = byte_range
        if self.missing:
            raise ClientError(
                {
                    "Error": {"Code": "NoSuchKey"},
                    "ResponseMetadata": {"HTTPStatusCode": 404},
                },
                "GetObject",
            )
        if self.invalid_range:
            raise ClientError(
                {
                    "Error": {"Code": "InvalidRange"},
                    "ResponseMetadata": {"HTTPStatusCode": 416},
                },
                "GetObject",
            )

        assert object_key == FILE_DOC["object_key"]
        if byte_range:
            content = b"lo wo"
            return {
                "Body": io.BytesIO(content),
                "ContentLength": len(content),
                "ContentRange": "bytes 3-7/11",
                "ETag": "\"etag-value\"",
            }
        return {
            "Body": io.BytesIO(b"hello world"),
            "ContentLength": 11,
            "ETag": "\"etag-value\"",
        }


@pytest.fixture
def fake_backend() -> tuple[ModelService, FakeStorage]:
    storage = FakeStorage()
    return ModelService(FakeRepository(), storage), storage


def test_download_endpoint_streams_file_as_attachment(
    fake_backend: tuple[ModelService, FakeStorage],
) -> None:
    service, _ = fake_backend
    response = download_model_file(
        "model-1",
        "nested/weights.bin",
        service,
        download=True,
        range_header=None,
    )
    stream = service.get_download_stream("model-1", "nested/weights.bin")

    assert stream.body.read() == b"hello world"
    assert response.status_code == 200
    assert response.media_type == "application/octet-stream"
    assert response.headers["content-length"] == "11"
    assert response.headers["accept-ranges"] == "bytes"
    assert response.headers["etag"] == "\"etag-value\""
    assert response.headers["content-disposition"].startswith(
        "attachment; filename=\"weights.bin\""
    )


def test_download_endpoint_forwards_range_header(
    fake_backend: tuple[ModelService, FakeStorage],
) -> None:
    service, storage = fake_backend
    response = download_model_file(
        "model-1",
        "nested/weights.bin",
        service,
        download=True,
        range_header="bytes=3-7",
    )

    assert storage.received_range == "bytes=3-7"
    assert response.status_code == 206
    assert response.headers["content-range"] == "bytes 3-7/11"
    assert response.headers["content-length"] == "5"


def test_download_endpoint_rejects_invalid_range(
    fake_backend: tuple[ModelService, FakeStorage],
) -> None:
    service, storage = fake_backend
    storage.invalid_range = True

    with pytest.raises(RangeNotSatisfiableError) as exc_info:
        download_model_file(
            "model-1",
            "nested/weights.bin",
            service,
            download=True,
            range_header="bytes=99-100",
        )

    exc = exc_info.value
    assert exc.status_code == 416
    assert exc.detail == "下载范围无效"
    assert exc.headers == {"Content-Range": "bytes */11"}


def test_download_endpoint_rejects_invalid_relative_path(
    fake_backend: tuple[ModelService, FakeStorage],
) -> None:
    service, _ = fake_backend

    with pytest.raises(BadRequestError) as exc_info:
        download_model_file(
            "model-1",
            "../weights.bin",
            service,
            download=True,
            range_header=None,
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "文件相对路径不合法"


def test_download_endpoint_returns_404_for_unknown_file(
    fake_backend: tuple[ModelService, FakeStorage],
) -> None:
    service, _ = fake_backend

    with pytest.raises(NotFoundError) as exc_info:
        download_model_file(
            "model-1",
            "missing.bin",
            service,
            download=True,
            range_header=None,
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "模型文件不存在"


def test_download_endpoint_maps_missing_s3_object_to_404(
    fake_backend: tuple[ModelService, FakeStorage],
) -> None:
    service, storage = fake_backend
    storage.missing = True

    with pytest.raises(NotFoundError) as exc_info:
        download_model_file(
            "model-1",
            "nested/weights.bin",
            service,
            download=True,
            range_header=None,
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "S3 中缺少对应模型文件"
