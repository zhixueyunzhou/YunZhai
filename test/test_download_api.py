from __future__ import annotations

import asyncio
import io

from botocore.exceptions import ClientError
from fastapi import HTTPException
import pytest

import app.main as main_module
from app.repository import serialize_file, serialize_model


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


async def collect_body(response) -> bytes:
    chunks: list[bytes] = []
    async for chunk in response.body_iterator:
        chunks.append(chunk)
    return b"".join(chunks)


@pytest.fixture
def fake_backend(monkeypatch: pytest.MonkeyPatch):
    storage = FakeStorage()
    monkeypatch.setattr(main_module, "repository", FakeRepository())
    monkeypatch.setattr(main_module, "storage", storage)
    return storage


def test_download_endpoint_streams_file_as_attachment(fake_backend: FakeStorage) -> None:
    response = asyncio.run(
        main_module.download_model_file(
            "model-1",
            "nested/weights.bin",
            download=True,
            range_header=None,
        )
    )
    body = asyncio.run(collect_body(response))

    assert response.status_code == 200
    assert body == b"hello world"
    assert response.media_type == "application/octet-stream"
    assert response.headers["content-length"] == "11"
    assert response.headers["accept-ranges"] == "bytes"
    assert response.headers["etag"] == "\"etag-value\""
    assert response.headers["content-disposition"].startswith(
        "attachment; filename=\"weights.bin\""
    )


def test_download_endpoint_forwards_range_header(fake_backend: FakeStorage) -> None:
    response = asyncio.run(
        main_module.download_model_file(
            "model-1",
            "nested/weights.bin",
            download=True,
            range_header="bytes=3-7",
        )
    )
    body = asyncio.run(collect_body(response))

    assert fake_backend.received_range == "bytes=3-7"
    assert response.status_code == 206
    assert body == b"lo wo"
    assert response.headers["content-range"] == "bytes 3-7/11"
    assert response.headers["content-length"] == "5"


def test_download_endpoint_rejects_invalid_range(fake_backend: FakeStorage) -> None:
    fake_backend.invalid_range = True

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            main_module.download_model_file(
                "model-1",
                "nested/weights.bin",
                download=True,
                range_header="bytes=99-100",
            )
        )

    assert exc_info.value.status_code == 416
    assert exc_info.value.headers == {"Content-Range": "bytes */11"}


def test_download_endpoint_returns_404_for_unknown_file(fake_backend: FakeStorage) -> None:
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            main_module.download_model_file(
                "model-1",
                "missing.bin",
                download=True,
                range_header=None,
            )
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "模型文件不存在"


def test_download_endpoint_maps_missing_s3_object_to_404(
    fake_backend: FakeStorage,
) -> None:
    fake_backend.missing = True

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            main_module.download_model_file(
                "model-1",
                "nested/weights.bin",
                download=True,
                range_header=None,
            )
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "S3 中缺少对应模型文件"

