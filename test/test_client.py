from __future__ import annotations

import json
from pathlib import Path
from threading import Lock
from typing import Any

import httpx
import pytest

from yunzhai import YunZhaiClient, YunZhaiError


def model_payload(
    *,
    model_id: str = "model-1",
    name: str = "demo-model",
    status: str = "ready",
    file_count: int = 1,
) -> dict[str, Any]:
    return {
        "id": model_id,
        "name": name,
        "source_folder": name,
        "bucket": "yunzhai",
        "prefix": f"models/{model_id}",
        "status": status,
        "file_count": file_count,
        "size_bytes": 11,
        "error": None,
        "created_at": "2026-12-21T10:00:00+00:00",
        "updated_at": "2026-12-21T10:01:00+00:00",
    }


def database_payload(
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
        "updated_at": "2026-12-21T10:01:00+00:00",
    }


def test_client_resolves_model_and_downloads_nested_file(tmp_path: Path) -> None:
    progress: list[tuple[int, int | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/api/models":
            return httpx.Response(200, json={"items": [model_payload()]})
        if request.method == "GET" and request.url.path == "/api/models/model-1":
            return httpx.Response(
                200,
                json={
                    **model_payload(),
                    "files": [
                        {
                            "relative_path": "nested/weights.bin",
                            "object_key": "models/model-1/nested/weights.bin",
                            "size_bytes": 11,
                            "content_type": "application/octet-stream",
                            "etag": "\"etag-value\"",
                            "uploaded_at": "2026-12-21T10:01:00+00:00",
                        }
                    ],
                },
            )
        if (
            request.method == "GET"
            and request.url.path == "/api/models/model-1/files/nested/weights.bin"
        ):
            return httpx.Response(
                200,
                content=b"hello world",
                headers={
                    "content-type": "application/octet-stream",
                    "content-length": "11",
                    "etag": "\"etag-value\"",
                },
            )
        return httpx.Response(404, json={"detail": "not found"})

    target = tmp_path / "downloads" / "nested" / "weights.bin"
    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        details = client.get_model("demo-model")
        assert details.model.id == "model-1"
        assert details.files[0].relative_path == "nested/weights.bin"

        written = client.download_file(
            details.model.id,
            details.files[0].relative_path,
            target,
            on_progress=lambda current, total: progress.append((current, total)),
        )

    assert written == 11
    assert target.read_bytes() == b"hello world"
    assert progress[-1] == (11, 11)
    assert not target.with_name(".weights.bin.part").exists()


def test_client_resumes_partial_download_with_range(tmp_path: Path) -> None:
    target = tmp_path / "weights.bin"
    partial = target.with_name(".weights.bin.part")
    partial.write_bytes(b"hel")
    received_range: str | None = None

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal received_range
        received_range = request.headers.get("range")
        return httpx.Response(
            206,
            content=b"lo",
            headers={
                "content-length": "2",
                "content-range": "bytes 3-4/5",
            },
        )

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        written = client.download_file(
            "model-1",
            "weights.bin",
            target,
            expected_size=5,
        )

    assert received_range == "bytes=3-"
    assert written == 5
    assert target.read_bytes() == b"hello"
    assert not partial.exists()


def test_client_uploads_small_file_directly_to_rustfs(tmp_path: Path) -> None:
    source = tmp_path / "model.txt"
    source.write_bytes(b"model-content")
    captured_body = b""
    captured_content_type: str | None = None
    completed_parts: list[dict[str, Any]] | None = None
    progress: list[tuple[int, int | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_body, captured_content_type, completed_parts
        if (
            request.method == "POST"
            and request.url.path == "/api/models/model-2/file-uploads"
        ):
            assert json.loads(request.read()) == {
                "relative_path": "nested/model.txt",
                "size_bytes": 13,
                "content_type": "text/plain",
            }
            return httpx.Response(
                200,
                json={
                    "upload_token": "upload-token-1",
                    "mode": "single",
                    "relative_path": "nested/model.txt",
                    "object_key": "models/model-2/nested/model.txt",
                    "size_bytes": 13,
                    "content_type": "text/plain",
                    "url": "http://rustfs.test/yunzhai/models/model-2/nested/model.txt?signature=1",
                    "parts": [],
                    "expires_in": 21600,
                },
            )
        if request.method == "PUT" and request.url.host == "rustfs.test":
            captured_body = request.read()
            captured_content_type = request.headers.get("content-type")
            return httpx.Response(200, headers={"etag": "\"direct-etag\""})
        if (
            request.method == "POST"
            and request.url.path
            == "/api/models/model-2/file-uploads/upload-token-1/complete"
        ):
            completed_parts = json.loads(request.read())["parts"]
            return httpx.Response(
                200,
                json={
                    "model_id": "model-2",
                    "relative_path": "nested/model.txt",
                    "object_key": "models/model-2/nested/model.txt",
                    "size_bytes": 13,
                    "etag": "\"direct-etag\"",
                    "model": model_payload(model_id="model-2", name="created-model"),
                },
            )
        return httpx.Response(404, json={"detail": "not found"})

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        model = client.upload_file(
            "model-2",
            source,
            "nested/model.txt",
            on_progress=lambda current, total: progress.append((current, total)),
        )

    assert model is not None
    assert model.id == "model-2"
    assert captured_body == b"model-content"
    assert captured_content_type == "text/plain"
    assert completed_parts == []
    assert progress[-1] == (13, 13)


def test_client_uploads_large_file_with_presigned_multipart_parts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("YUNZHAI_UPLOAD_CONCURRENCY", "2")
    source = tmp_path / "weights.bin"
    source.write_bytes(b"0123456789")
    uploaded_parts: dict[str, bytes] = {}
    uploaded_lengths: dict[str, str | None] = {}
    completed_parts: list[dict[str, Any]] | None = None
    progress: list[tuple[int, int | None]] = []
    lock = Lock()

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal completed_parts
        if (
            request.method == "POST"
            and request.url.path == "/api/models/model-2/file-uploads"
        ):
            return httpx.Response(
                200,
                json={
                    "upload_token": "upload-token-2",
                    "mode": "multipart",
                    "relative_path": "weights.bin",
                    "object_key": "models/model-2/weights.bin",
                    "size_bytes": 10,
                    "content_type": "application/octet-stream",
                    "url": None,
                    "parts": [
                        {
                            "part_number": 1,
                            "size_bytes": 6,
                            "url": "http://rustfs.test/upload/part-1?signature=1",
                        },
                        {
                            "part_number": 2,
                            "size_bytes": 4,
                            "url": "http://rustfs.test/upload/part-2?signature=2",
                        },
                    ],
                    "expires_in": 21600,
                },
            )
        if request.method == "PUT" and request.url.host == "rustfs.test":
            body = request.read()
            with lock:
                uploaded_parts[request.url.path] = body
                uploaded_lengths[request.url.path] = request.headers.get(
                    "content-length"
                )
            return httpx.Response(
                200,
                headers={"etag": f"\"etag-{request.url.path.rsplit('-', 1)[-1]}\""},
            )
        if (
            request.method == "POST"
            and request.url.path
            == "/api/models/model-2/file-uploads/upload-token-2/complete"
        ):
            completed_parts = json.loads(request.read())["parts"]
            return httpx.Response(
                200,
                json={
                    "model_id": "model-2",
                    "relative_path": "weights.bin",
                    "object_key": "models/model-2/weights.bin",
                    "size_bytes": 10,
                    "etag": "\"final-etag\"",
                    "model": model_payload(model_id="model-2", name="created-model"),
                },
            )
        return httpx.Response(404, json={"detail": "not found"})

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        model = client.upload_file(
            "model-2",
            source,
            "weights.bin",
            on_progress=lambda current, total: progress.append((current, total)),
        )

    assert model is not None
    assert uploaded_parts == {
        "/upload/part-1": b"012345",
        "/upload/part-2": b"6789",
    }
    assert uploaded_lengths == {
        "/upload/part-1": "6",
        "/upload/part-2": "4",
    }
    assert completed_parts == [
        {"part_number": 1, "etag": "\"etag-1\""},
        {"part_number": 2, "etag": "\"etag-2\""},
    ]
    assert progress[-1] == (10, 10)


def test_client_aborts_multipart_upload_after_rustfs_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("yunzhai.client.time.sleep", lambda _: None)
    source = tmp_path / "weights.bin"
    source.write_bytes(b"abc")
    aborted = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal aborted
        if (
            request.method == "POST"
            and request.url.path == "/api/models/model-2/file-uploads"
        ):
            return httpx.Response(
                200,
                json={
                    "upload_token": "upload-token-fail",
                    "mode": "multipart",
                    "relative_path": "weights.bin",
                    "object_key": "models/model-2/weights.bin",
                    "size_bytes": 3,
                    "content_type": "application/octet-stream",
                    "url": None,
                    "parts": [
                        {
                            "part_number": 1,
                            "size_bytes": 3,
                            "url": "http://rustfs.test/upload/part-1",
                        }
                    ],
                    "expires_in": 21600,
                },
            )
        if request.method == "PUT" and request.url.host == "rustfs.test":
            request.read()
            return httpx.Response(500, text="<Error>storage failed</Error>")
        if (
            request.method == "DELETE"
            and request.url.path
            == "/api/models/model-2/file-uploads/upload-token-fail"
        ):
            aborted = True
            return httpx.Response(204)
        return httpx.Response(404, json={"detail": "not found"})

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(YunZhaiError, match="分片 1/1 上传失败"):
            client.upload_file("model-2", source, "weights.bin")

    assert aborted is True


def test_client_retries_transient_rustfs_timeout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("yunzhai.client.time.sleep", lambda _: None)
    source = tmp_path / "weights.bin"
    source.write_bytes(b"abc")
    attempts = 0
    lock = Lock()

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        if (
            request.method == "POST"
            and request.url.path == "/api/models/model-2/file-uploads"
        ):
            return httpx.Response(
                200,
                json={
                    "upload_token": "upload-token-retry",
                    "mode": "multipart",
                    "relative_path": "weights.bin",
                    "object_key": "models/model-2/weights.bin",
                    "size_bytes": 3,
                    "content_type": "application/octet-stream",
                    "url": None,
                    "parts": [
                        {
                            "part_number": 1,
                            "size_bytes": 3,
                            "url": "http://rustfs.test/upload/part-1",
                        }
                    ],
                    "expires_in": 21600,
                },
            )
        if request.method == "PUT" and request.url.host == "rustfs.test":
            with lock:
                attempts += 1
                attempt = attempts
            if attempt == 1:
                raise httpx.ConnectTimeout("timed out")
            assert request.read() == b"abc"
            return httpx.Response(200, headers={"etag": "\"etag-retry\""})
        if (
            request.method == "POST"
            and request.url.path
            == "/api/models/model-2/file-uploads/upload-token-retry/complete"
        ):
            assert json.loads(request.read())["parts"] == [
                {"part_number": 1, "etag": "\"etag-retry\""}
            ]
            return httpx.Response(
                200,
                json={
                    "model_id": "model-2",
                    "relative_path": "weights.bin",
                    "object_key": "models/model-2/weights.bin",
                    "size_bytes": 3,
                    "etag": "\"etag-retry\"",
                    "model": model_payload(model_id="model-2", name="created-model"),
                },
            )
        return httpx.Response(404, json={"detail": "not found"})

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        model = client.upload_file("model-2", source, "weights.bin")

    assert model is not None
    assert attempts == 2


def test_client_rejects_ambiguous_model_name() -> None:
    items = [
        model_payload(model_id="model-a", name="same-name"),
        model_payload(model_id="model-b", name="same-name"),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/api/models":
            return httpx.Response(200, json={"items": items})
        return httpx.Response(404, json={"detail": "not found"})

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(YunZhaiError, match="model-a") as exc_info:
            client.resolve_model("same-name")

    assert "model-b" in str(exc_info.value)


def test_client_resolves_repository_id_with_platform_separator() -> None:
    item = model_payload(
        model_id="model-qwen",
        name="Qwen/Qwen3.5-0.8B",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/api/models":
            return httpx.Response(200, json={"items": [item]})
        return httpx.Response(404, json={"detail": "not found"})

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        resolved = client.resolve_model(r"qwen\Qwen3.5-0.8B")

    assert resolved.id == "model-qwen"


def test_client_normalizes_repo_id_when_creating_model() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.read())
        return httpx.Response(
            201,
            json=model_payload(model_id="model-qwen", name="Qwen/Qwen3.5-0.8B"),
        )

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        model = client.create_model(r"Qwen\Qwen3.5-0.8B", "Qwen3.5-0.8B")

    assert model.name == "Qwen/Qwen3.5-0.8B"
    assert captured["body"]["name"] == "Qwen/Qwen3.5-0.8B"


def test_client_deletes_model_with_repository_confirmation() -> None:
    captured: dict[str, Any] = {}
    item = model_payload(
        model_id="model-qwen",
        name="Qwen/Qwen3.5-0.8B",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/api/models":
            return httpx.Response(200, json={"items": [item]})
        if (
            request.method == "DELETE"
            and request.url.path == "/api/models/model-qwen"
        ):
            captured["body"] = json.loads(request.read())
            return httpx.Response(
                200,
                json={
                    "id": "model-qwen",
                    "name": "Qwen/Qwen3.5-0.8B",
                    "deleted_objects": 15,
                },
            )
        return httpx.Response(404, json={"detail": "not found"})

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        result = client.delete_model("Qwen/Qwen3.5-0.8B")

    assert captured["body"] == {"confirm_name": "Qwen/Qwen3.5-0.8B"}
    assert result["deleted_objects"] == 15


def test_client_download_surfaces_server_error(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "模型文件不存在"})

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(YunZhaiError, match="模型文件不存在"):
            client.download_file("model-1", "missing.bin", tmp_path / "missing.bin")


def test_client_status_returns_health_payload() -> None:
    expected = {
        "status": "ok",
        "mongo": {"ok": True},
        "s3": {"ok": True, "bucket": "yunzhai", "endpoint": "http://127.0.0.1:9000"},
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/health"
        return httpx.Response(200, json=expected)

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        assert client.status() == expected


def test_client_uploads_and_downloads_database_file(tmp_path: Path) -> None:
    source = tmp_path / "backup.sql"
    source.write_bytes(b"select 1;")
    requests: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append((request.method, request.url.path))
        if (
            request.method == "POST"
            and request.url.path == "/api/databases/db-1/file-uploads"
        ):
            return httpx.Response(
                200,
                json={
                    "upload_token": "db-upload-token",
                    "mode": "single",
                    "relative_path": "backup.sql",
                    "object_key": "databases/db-1/backup.sql",
                    "size_bytes": 9,
                    "content_type": "application/sql",
                    "url": "http://rustfs.test/databases/db-1/backup.sql",
                    "parts": [],
                    "expires_in": 21600,
                },
            )
        if request.method == "PUT" and request.url.host == "rustfs.test":
            assert request.read() == b"select 1;"
            return httpx.Response(200, headers={"etag": "\"db-etag\""})
        if (
            request.method == "POST"
            and request.url.path
            == "/api/databases/db-1/file-uploads/db-upload-token/complete"
        ):
            return httpx.Response(
                200,
                json={
                    "database_id": "db-1",
                    "relative_path": "backup.sql",
                    "object_key": "databases/db-1/backup.sql",
                    "size_bytes": 9,
                    "etag": "\"db-etag\"",
                    "database": database_payload(),
                },
            )
        if (
            request.method == "GET"
            and request.url.path == "/api/databases/db-1/files/backup.sql"
        ):
            return httpx.Response(
                200,
                content=b"select 1;",
                headers={"content-length": "9"},
            )
        return httpx.Response(404, json={"detail": "not found"})

    target = tmp_path / "downloads" / "backup.sql"
    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        database = client.upload_database_file(
            "db-1",
            source,
            "backup.sql",
        )
        assert database is not None
        assert database.prefix == "databases/db-1"

        written = client.download_database_file(
            "db-1",
            "backup.sql",
            target,
            expected_size=9,
        )

    assert written == 9
    assert target.read_bytes() == b"select 1;"
    assert (
        "GET",
        "/api/databases/db-1/files/backup.sql",
    ) in requests


def test_client_lists_and_gets_database_details() -> None:
    file = {
        "relative_path": "backup.sql",
        "object_key": "databases/db-1/backup.sql",
        "size_bytes": 10,
        "content_type": "application/sql",
        "etag": "\"etag\"",
        "uploaded_at": "2026-12-21T10:01:00+00:00",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/api/databases":
            return httpx.Response(200, json={"items": [database_payload()]})
        if request.method == "GET" and request.url.path == "/api/databases/db-1":
            return httpx.Response(
                200,
                json={**database_payload(), "files": [file]},
            )
        return httpx.Response(404, json={"detail": "not found"})

    with YunZhaiClient(
        endpoint="http://yunzhai.test",
        transport=httpx.MockTransport(handler),
    ) as client:
        items = client.list_databases()
        details = client.get_database("mysql/prod-backup")

    assert items[0].id == "db-1"
    assert details.database.name == "mysql/prod-backup"
    assert details.files[0].relative_path == "backup.sql"

