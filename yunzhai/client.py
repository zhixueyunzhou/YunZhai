from __future__ import annotations

import mimetypes
import os
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Any
from urllib.parse import quote

import httpx

from .naming import normalize_repo_id, normalize_repo_reference

DEFAULT_ENDPOINT = "http://127.0.0.1:8000"
DEFAULT_TIMEOUT = 300.0
UPLOAD_CONNECT_TIMEOUT = 60.0
UPLOAD_MAX_ATTEMPTS = 4
UPLOAD_RETRY_BASE_DELAY = 1.0


class _ProgressReader:
    def __init__(
        self,
        handle: Any,
        *,
        start: int = 0,
        length: int,
        on_chunk: Callable[[int], None] | None = None,
    ) -> None:
        self._handle = handle
        self._start = start
        self._length = max(0, length)
        self._position = 0
        self._on_chunk = on_chunk

    def read(self, size: int = -1) -> bytes:
        remaining = self._length - self._position
        if remaining <= 0:
            return b""
        if size < 0 or size > remaining:
            size = remaining

        self._handle.seek(self._start + self._position)
        chunk = self._handle.read(size)
        if chunk:
            self._position += len(chunk)
            if self._on_chunk is not None:
                self._on_chunk(len(chunk))
        return chunk

    def tell(self) -> int:
        return self._position

    def seek(self, offset: int, whence: int = os.SEEK_SET) -> int:
        if whence == os.SEEK_SET:
            position = offset
        elif whence == os.SEEK_CUR:
            position = self._position + offset
        elif whence == os.SEEK_END:
            position = self._length + offset
        else:
            raise ValueError(f"unsupported seek mode: {whence}")
        self._position = max(0, min(position, self._length))
        return self._position

    def __iter__(self):
        while chunk := self.read(64 * 1024):
            yield chunk


class YunZhaiError(RuntimeError):
    """云斋客户端或服务端操作失败。"""


@dataclass(frozen=True, slots=True)
class ModelInfo:
    id: str
    name: str
    source_folder: str
    bucket: str
    prefix: str
    status: str
    file_count: int
    size_bytes: int
    error: str | None
    created_at: str | None
    updated_at: str | None

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> ModelInfo:
        return cls(
            id=str(payload.get("id", "")),
            name=str(payload.get("name", "")),
            source_folder=str(payload.get("source_folder") or payload.get("name") or ""),
            bucket=str(payload.get("bucket") or ""),
            prefix=str(payload.get("prefix") or ""),
            status=str(payload.get("status") or "uploading"),
            file_count=int(payload.get("file_count") or 0),
            size_bytes=int(payload.get("size_bytes") or 0),
            error=str(payload["error"]) if payload.get("error") else None,
            created_at=str(payload["created_at"]) if payload.get("created_at") else None,
            updated_at=str(payload["updated_at"]) if payload.get("updated_at") else None,
        )


@dataclass(frozen=True, slots=True)
class ModelFile:
    relative_path: str
    object_key: str
    size_bytes: int
    content_type: str | None
    etag: str | None
    uploaded_at: str | None

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> ModelFile:
        return cls(
            relative_path=str(payload.get("relative_path") or ""),
            object_key=str(payload.get("object_key") or ""),
            size_bytes=int(payload.get("size_bytes") or 0),
            content_type=(
                str(payload["content_type"]) if payload.get("content_type") else None
            ),
            etag=str(payload["etag"]) if payload.get("etag") else None,
            uploaded_at=str(payload["uploaded_at"]) if payload.get("uploaded_at") else None,
        )


@dataclass(frozen=True, slots=True)
class ModelDetails:
    model: ModelInfo
    files: tuple[ModelFile, ...]


DatabaseInfo = ModelInfo


@dataclass(frozen=True, slots=True)
class DatabaseDetails:
    database: DatabaseInfo
    files: tuple[ModelFile, ...]


@dataclass(frozen=True, slots=True)
class UploadPartGrant:
    part_number: int
    size_bytes: int
    url: str

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> UploadPartGrant:
        return cls(
            part_number=int(payload.get("part_number") or 0),
            size_bytes=int(payload.get("size_bytes") or 0),
            url=str(payload.get("url") or ""),
        )


@dataclass(frozen=True, slots=True)
class FileUploadGrant:
    upload_token: str
    mode: str
    relative_path: str
    object_key: str
    size_bytes: int
    content_type: str
    url: str | None
    parts: tuple[UploadPartGrant, ...]

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> FileUploadGrant:
        raw_parts = payload.get("parts")
        parts = (
            tuple(
                UploadPartGrant.from_payload(item)
                for item in raw_parts
                if isinstance(item, dict)
            )
            if isinstance(raw_parts, list)
            else ()
        )
        return cls(
            upload_token=str(payload.get("upload_token") or ""),
            mode=str(payload.get("mode") or ""),
            relative_path=str(payload.get("relative_path") or ""),
            object_key=str(payload.get("object_key") or ""),
            size_bytes=int(payload.get("size_bytes") or 0),
            content_type=str(
                payload.get("content_type") or "application/octet-stream"
            ),
            url=str(payload["url"]) if payload.get("url") else None,
            parts=parts,
        )


class YunZhaiClient:
    def __init__(
        self,
        endpoint: str | None = None,
        timeout: float | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        resolved_endpoint = (
            endpoint or os.getenv("YUNZHAI_ENDPOINT") or DEFAULT_ENDPOINT
        ).strip()
        if not resolved_endpoint.startswith(("http://", "https://")):
            raise YunZhaiError("endpoint 必须以 http:// 或 https:// 开头")

        self.endpoint = resolved_endpoint.rstrip("/")
        self.timeout = timeout if timeout is not None else self._timeout_from_env()
        self.upload_concurrency = self._upload_concurrency_from_env()

        headers: dict[str, str] = {"User-Agent": "yunzhai-cli"}
        token = os.getenv("YUNZHAI_TOKEN", "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"

        self._client = httpx.Client(
            base_url=self.endpoint,
            timeout=httpx.Timeout(self.timeout, connect=10.0),
            headers=headers,
            transport=transport,
            follow_redirects=True,
        )
        self._upload_client = httpx.Client(
            timeout=httpx.Timeout(
                self.timeout,
                connect=UPLOAD_CONNECT_TIMEOUT,
                pool=UPLOAD_CONNECT_TIMEOUT,
            ),
            headers={"User-Agent": "yunzhai-cli"},
            transport=transport,
            follow_redirects=True,
        )

    @staticmethod
    def _timeout_from_env() -> float:
        raw_value = os.getenv("YUNZHAI_TIMEOUT", "").strip()
        if not raw_value:
            return DEFAULT_TIMEOUT
        try:
            timeout = float(raw_value)
        except ValueError as exc:
            raise YunZhaiError("YUNZHAI_TIMEOUT 必须是数字") from exc
        if timeout <= 0:
            raise YunZhaiError("YUNZHAI_TIMEOUT 必须大于 0")
        return timeout

    @staticmethod
    def _upload_concurrency_from_env() -> int:
        raw_value = os.getenv("YUNZHAI_UPLOAD_CONCURRENCY", "4").strip()
        try:
            concurrency = int(raw_value)
        except ValueError as exc:
            raise YunZhaiError("YUNZHAI_UPLOAD_CONCURRENCY 必须是整数") from exc
        if not 1 <= concurrency <= 16:
            raise YunZhaiError("YUNZHAI_UPLOAD_CONCURRENCY 必须在 1 到 16 之间")
        return concurrency

    def __enter__(self) -> YunZhaiClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        try:
            self._client.close()
        finally:
            self._upload_client.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            return self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise YunZhaiError(f"无法连接云斋服务 {self.endpoint}：{exc}") from exc

    @staticmethod
    def _response_detail(response: httpx.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            payload = None

        if isinstance(payload, dict):
            detail = payload.get("detail")
            if isinstance(detail, str) and detail:
                return detail
            if isinstance(detail, list):
                messages = [
                    str(item["msg"])
                    for item in detail
                    if isinstance(item, dict) and item.get("msg")
                ]
                if messages:
                    return "；".join(messages)

        text = response.text.strip()
        if text:
            return text
        return f"请求失败（HTTP {response.status_code}）"

    def _ensure_success(self, response: httpx.Response) -> None:
        if response.is_success:
            return
        raise YunZhaiError(self._response_detail(response))

    def _request_json(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        response = self._request(method, path, **kwargs)
        self._ensure_success(response)
        try:
            payload = response.json()
        except ValueError as exc:
            raise YunZhaiError("云斋服务返回了无法解析的 JSON") from exc
        if not isinstance(payload, dict):
            raise YunZhaiError("云斋服务返回的数据格式不正确")
        return payload

    @staticmethod
    def _upload_response_error(
        response: httpx.Response,
        label: str,
    ) -> YunZhaiError:
        detail = response.text.strip()
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if isinstance(payload, dict):
            detail = YunZhaiClient._response_detail(response)
        detail = detail[:500]
        suffix = f"：{detail}" if detail else ""
        return YunZhaiError(
            f"RustFS {label}失败（HTTP {response.status_code}）{suffix}"
        )

    def _put_to_upload_url(
        self,
        url: str,
        *,
        open_content: Callable[[Callable[[int], None]], tuple[Any, Any]],
        label: str,
        headers: dict[str, str] | None = None,
        on_attempt_start: Callable[[], None] | None = None,
        on_attempt_progress: Callable[[int], None] | None = None,
    ) -> httpx.Response:
        last_error: httpx.TransportError | None = None
        for attempt in range(1, UPLOAD_MAX_ATTEMPTS + 1):
            if on_attempt_start is not None:
                on_attempt_start()
            attempt_bytes = 0

            def on_chunk(amount: int) -> None:
                nonlocal attempt_bytes
                attempt_bytes += amount
                if on_attempt_progress is not None:
                    on_attempt_progress(attempt_bytes)

            handle, content = open_content(on_chunk)
            try:
                response = self._upload_client.put(
                    url,
                    content=content,
                    headers=headers,
                )
            except httpx.TransportError as exc:
                last_error = exc
                if attempt < UPLOAD_MAX_ATTEMPTS:
                    time.sleep(UPLOAD_RETRY_BASE_DELAY * (2 ** (attempt - 1)))
                    continue
                break
            finally:
                handle.close()

            if response.is_success:
                return response

            retryable_status = response.status_code in {408, 429} or (
                response.status_code >= 500
            )
            if retryable_status and attempt < UPLOAD_MAX_ATTEMPTS:
                time.sleep(UPLOAD_RETRY_BASE_DELAY * (2 ** (attempt - 1)))
                continue
            raise self._upload_response_error(response, label)

        error_type = type(last_error).__name__ if last_error else "未知错误"
        detail = f"：{last_error}" if last_error else ""
        raise YunZhaiError(
            f"RustFS {label}超时或网络异常，已重试 {UPLOAD_MAX_ATTEMPTS} 次"
            f"（{error_type}{detail}）"
        ) from last_error

    def status(self) -> dict[str, Any]:
        return self._request_json("GET", "/api/health")

    @staticmethod
    def _resource_endpoint(resource_type: str) -> str:
        if resource_type == "database":
            return "databases"
        if resource_type == "model":
            return "models"
        raise YunZhaiError(f"不支持的仓库类型：{resource_type}")

    def _list_resources(
        self,
        resource_type: str,
        label: str,
    ) -> list[ModelInfo]:
        endpoint = self._resource_endpoint(resource_type)
        payload = self._request_json("GET", f"/api/{endpoint}")
        items = payload.get("items")
        if not isinstance(items, list):
            raise YunZhaiError(f"{label}列表格式不正确")
        return [ModelInfo.from_payload(item) for item in items if isinstance(item, dict)]

    def list_models(self) -> list[ModelInfo]:
        return self._list_resources("model", "模型")

    def list_databases(self) -> list[DatabaseInfo]:
        return self._list_resources("database", "数据库")

    def _resolve_resource(
        self,
        resource_type: str,
        reference: str,
        label: str,
    ) -> ModelInfo:
        normalized = reference.strip()
        if not normalized:
            raise YunZhaiError(f"{label} ID 或名称不能为空")

        resources = self._list_resources(resource_type, label)
        for resource in resources:
            if resource.id == normalized:
                return resource

        try:
            normalized_reference = normalize_repo_reference(normalized)
        except ValueError as exc:
            raise YunZhaiError(str(exc)) from exc

        matches = [
            resource
            for resource in resources
            if normalize_repo_reference(resource.name).casefold()
            == normalized_reference.casefold()
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            ids = "、".join(resource.id for resource in matches)
            raise YunZhaiError(
                f"仓库名称“{normalized}”存在多个匹配，请先整理重复记录：{ids}"
            )

        raise YunZhaiError(f"未找到{label}：{normalized}")

    def resolve_model(self, reference: str) -> ModelInfo:
        return self._resolve_resource("model", reference, "模型")

    def resolve_database(self, reference: str) -> DatabaseInfo:
        return self._resolve_resource("database", reference, "数据库")

    @staticmethod
    def _file_items_from_details(payload: dict[str, Any]) -> tuple[ModelFile, ...]:
        files = payload.get("files")
        return (
            tuple(ModelFile.from_payload(item) for item in files if isinstance(item, dict))
            if isinstance(files, list)
            else ()
        )

    def _get_resource_payload(
        self,
        resource_type: str,
        reference: str,
        label: str,
    ) -> dict[str, Any]:
        resource = self._resolve_resource(resource_type, reference, label)
        endpoint = self._resource_endpoint(resource_type)
        return self._request_json(
            "GET",
            f"/api/{endpoint}/{quote(resource.id, safe='')}",
        )

    def get_model(self, reference: str) -> ModelDetails:
        payload = self._get_resource_payload("model", reference, "模型")
        return ModelDetails(
            model=ModelInfo.from_payload(payload),
            files=self._file_items_from_details(payload),
        )

    def get_database(self, reference: str) -> DatabaseDetails:
        payload = self._get_resource_payload("database", reference, "数据库")
        return DatabaseDetails(
            database=DatabaseInfo.from_payload(payload),
            files=self._file_items_from_details(payload),
        )

    def _create_resource(
        self,
        resource_type: str,
        name: str,
        source_folder: str,
    ) -> ModelInfo:
        try:
            normalized_name = normalize_repo_id(name)
        except ValueError as exc:
            raise YunZhaiError(str(exc)) from exc
        endpoint = self._resource_endpoint(resource_type)
        payload = self._request_json(
            "POST",
            f"/api/{endpoint}",
            json={"name": normalized_name, "source_folder": source_folder},
        )
        return ModelInfo.from_payload(payload)

    def create_model(self, name: str, source_folder: str) -> ModelInfo:
        return self._create_resource("model", name, source_folder)

    def create_database(self, name: str, source_folder: str) -> DatabaseInfo:
        return self._create_resource("database", name, source_folder)

    def _rename_resource(
        self,
        resource_type: str,
        reference: str,
        new_name: str,
        label: str,
    ) -> ModelInfo:
        resource = self._resolve_resource(resource_type, reference, label)
        try:
            normalized_name = normalize_repo_id(new_name)
        except ValueError as exc:
            raise YunZhaiError(str(exc)) from exc
        endpoint = self._resource_endpoint(resource_type)
        payload = self._request_json(
            "PATCH",
            f"/api/{endpoint}/{quote(resource.id, safe='')}",
            json={"name": normalized_name},
        )
        return ModelInfo.from_payload(payload)

    def rename_model(self, reference: str, new_name: str) -> ModelInfo:
        return self._rename_resource("model", reference, new_name, "模型")

    def rename_database(self, reference: str, new_name: str) -> DatabaseInfo:
        return self._rename_resource("database", reference, new_name, "数据库")

    def _delete_resource(
        self,
        resource_type: str,
        reference: str,
        confirm_name: str | None,
        label: str,
    ) -> dict[str, Any]:
        resource = self._resolve_resource(resource_type, reference, label)
        endpoint = self._resource_endpoint(resource_type)
        return self._request_json(
            "DELETE",
            f"/api/{endpoint}/{quote(resource.id, safe='')}",
            json={"confirm_name": confirm_name or resource.name},
        )

    def delete_model(
        self,
        reference: str,
        confirm_name: str | None = None,
    ) -> dict[str, Any]:
        return self._delete_resource(
            "model",
            reference,
            confirm_name,
            "模型",
        )

    def delete_database(
        self,
        reference: str,
        confirm_name: str | None = None,
    ) -> dict[str, Any]:
        return self._delete_resource(
            "database",
            reference,
            confirm_name,
            "数据库",
        )

    def _abort_file_upload(
        self,
        resource_id: str,
        upload_token: str,
        resource_type: str = "model",
    ) -> None:
        endpoint = self._resource_endpoint(resource_type)
        response = self._request(
            "DELETE",
            (
                f"/api/{endpoint}/{quote(resource_id, safe='')}/file-uploads/"
                f"{quote(upload_token, safe='')}"
            ),
        )
        self._ensure_success(response)

    def _upload_resource_file(
        self,
        resource_type: str,
        resource_id: str,
        local_path: Path,
        relative_path: str,
        *,
        on_progress: Callable[[int, int | None], None] | None = None,
    ) -> ModelInfo | None:
        endpoint = self._resource_endpoint(resource_type)
        path = Path(local_path)
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"

        try:
            total_bytes = path.stat().st_size
        except OSError as exc:
            raise YunZhaiError(f"无法读取本地文件 {path}：{exc}") from exc

        grant_payload = self._request_json(
            "POST",
            f"/api/{endpoint}/{quote(resource_id, safe='')}/file-uploads",
            json={
                "relative_path": relative_path,
                "size_bytes": total_bytes,
                "content_type": content_type,
            },
        )
        grant = FileUploadGrant.from_payload(grant_payload)
        if not grant.upload_token:
            raise YunZhaiError("云斋服务未返回上传会话标识")
        if grant.size_bytes != total_bytes:
            try:
                self._abort_file_upload(
                    resource_id,
                    grant.upload_token,
                    resource_type,
                )
            except YunZhaiError:
                pass
            raise YunZhaiError(
                f"服务端记录的文件大小不一致：本地 {total_bytes}，服务端 {grant.size_bytes}"
            )

        completed_payload: dict[str, Any]
        try:
            if grant.mode == "single":
                if not grant.url:
                    raise YunZhaiError("云斋服务未返回上传地址")
                progress_cap = max(0, total_bytes - 1) if total_bytes else 0

                def on_attempt_progress(attempt_bytes: int) -> None:
                    if on_progress is not None:
                        on_progress(
                            min(attempt_bytes, progress_cap),
                            total_bytes,
                        )

                def open_single_content(
                    on_chunk: Callable[[int], None],
                ) -> tuple[Any, Any]:
                    handle = path.open("rb")
                    stream = _ProgressReader(
                        handle,
                        start=0,
                        length=total_bytes,
                        on_chunk=on_chunk,
                    )
                    return handle, stream

                try:
                    self._put_to_upload_url(
                        grant.url,
                        open_content=open_single_content,
                        label="文件上传",
                        headers={"Content-Type": grant.content_type},
                        on_attempt_progress=on_attempt_progress,
                    )
                except OSError as exc:
                    raise YunZhaiError(f"无法读取本地文件 {path}：{exc}") from exc
                if on_progress is not None:
                    on_progress(total_bytes, total_bytes)
                parts_payload: list[dict[str, Any]] = []
            elif grant.mode == "multipart":
                parts_payload = self._upload_multipart_parts(
                    path,
                    grant,
                    on_progress,
                )
            else:
                raise YunZhaiError(f"不支持的上传模式：{grant.mode}")

            completed_payload = self._request_json(
                "POST",
                (
                    f"/api/{endpoint}/{quote(resource_id, safe='')}/file-uploads/"
                    f"{quote(grant.upload_token, safe='')}/complete"
                ),
                json={"parts": parts_payload},
            )
        except Exception:
            try:
                self._abort_file_upload(
                    resource_id,
                    grant.upload_token,
                    resource_type,
                )
            except YunZhaiError:
                pass
            raise

        resource_payload = completed_payload.get(
            "database" if resource_type == "database" else "model"
        )
        if isinstance(resource_payload, dict):
            return ModelInfo.from_payload(resource_payload)
        return None

    def upload_file(
        self,
        model_id: str,
        local_path: Path,
        relative_path: str,
        *,
        on_progress: Callable[[int, int | None], None] | None = None,
    ) -> ModelInfo | None:
        return self._upload_resource_file(
            "model",
            model_id,
            local_path,
            relative_path,
            on_progress=on_progress,
        )

    def upload_database_file(
        self,
        database_id: str,
        local_path: Path,
        relative_path: str,
        *,
        on_progress: Callable[[int, int | None], None] | None = None,
    ) -> DatabaseInfo | None:
        return self._upload_resource_file(
            "database",
            database_id,
            local_path,
            relative_path,
            on_progress=on_progress,
        )

    def _upload_multipart_parts(
        self,
        path: Path,
        grant: FileUploadGrant,
        on_progress: Callable[[int, int | None], None] | None,
    ) -> list[dict[str, Any]]:
        if not grant.parts:
            raise YunZhaiError("云斋服务未返回分片上传地址")

        jobs: list[tuple[UploadPartGrant, int]] = []
        offset = 0
        for expected_number, part in enumerate(
            sorted(grant.parts, key=lambda item: item.part_number),
            start=1,
        ):
            if part.part_number != expected_number or part.size_bytes <= 0 or not part.url:
                raise YunZhaiError("云斋服务返回了无效的分片上传信息")
            jobs.append((part, offset))
            offset += part.size_bytes

        if offset != grant.size_bytes:
            raise YunZhaiError("云斋服务返回的分片总大小与文件大小不一致")

        progress_lock = Lock()
        completed_by_part = {part.part_number: 0 for part, _ in jobs}
        active_by_part = {part.part_number: 0 for part, _ in jobs}
        last_reported = 0

        def report_progress(*, final: bool = False) -> None:
            nonlocal last_reported
            if final:
                current = grant.size_bytes
            else:
                progress_cap = max(0, grant.size_bytes - 1)
                current = min(
                    sum(completed_by_part.values())
                    + sum(active_by_part.values()),
                    progress_cap,
                )
            if final or current > last_reported:
                last_reported = current
                if on_progress is not None:
                    on_progress(current, grant.size_bytes)

        def upload_part(job: tuple[UploadPartGrant, int]) -> dict[str, Any]:
            part, start = job

            def on_attempt_start() -> None:
                with progress_lock:
                    active_by_part[part.part_number] = 0

            def on_attempt_progress(attempt_bytes: int) -> None:
                with progress_lock:
                    active_by_part[part.part_number] = attempt_bytes
                    report_progress()

            def open_part_content(
                on_chunk: Callable[[int], None],
            ) -> tuple[Any, Any]:
                handle = path.open("rb")
                stream = _ProgressReader(
                    handle,
                    start=start,
                    length=part.size_bytes,
                    on_chunk=on_chunk,
                )
                return handle, stream

            try:
                response = self._put_to_upload_url(
                    part.url,
                    open_content=open_part_content,
                    label=f"分片 {part.part_number}/{len(grant.parts)} 上传",
                    on_attempt_start=on_attempt_start,
                    on_attempt_progress=on_attempt_progress,
                )
            except OSError as exc:
                raise YunZhaiError(f"无法读取本地文件 {path}：{exc}") from exc

            with progress_lock:
                completed_by_part[part.part_number] = part.size_bytes
                active_by_part[part.part_number] = 0
                report_progress()

            etag = response.headers.get("etag")
            if not etag:
                raise YunZhaiError(
                    f"RustFS 未返回分片 {part.part_number} 的 ETag"
                )
            return {
                "part_number": part.part_number,
                "etag": etag,
            }

        worker_count = min(self.upload_concurrency, len(jobs))
        if worker_count == 1:
            results = [upload_part(job) for job in jobs]
        else:
            with ThreadPoolExecutor(max_workers=worker_count) as executor:
                results = list(executor.map(upload_part, jobs))

        with progress_lock:
            report_progress(final=True)

        return sorted(results, key=lambda item: item["part_number"])

    def _complete_resource(
        self,
        resource_type: str,
        resource_id: str,
    ) -> ModelInfo:
        endpoint = self._resource_endpoint(resource_type)
        payload = self._request_json(
            "POST",
            f"/api/{endpoint}/{quote(resource_id, safe='')}/complete",
        )
        return ModelInfo.from_payload(payload)

    def complete_model(self, model_id: str) -> ModelInfo:
        return self._complete_resource("model", model_id)

    def complete_database(self, database_id: str) -> DatabaseInfo:
        return self._complete_resource("database", database_id)

    def _fail_resource(
        self,
        resource_type: str,
        resource_id: str,
        reason: str,
    ) -> ModelInfo:
        endpoint = self._resource_endpoint(resource_type)
        payload = self._request_json(
            "POST",
            f"/api/{endpoint}/{quote(resource_id, safe='')}/fail",
            params={"reason": reason},
        )
        return ModelInfo.from_payload(payload)

    def fail_model(self, model_id: str, reason: str) -> ModelInfo:
        return self._fail_resource("model", model_id, reason)

    def fail_database(self, database_id: str, reason: str) -> DatabaseInfo:
        return self._fail_resource("database", database_id, reason)

    def _download_resource_file(
        self,
        resource_type: str,
        resource_id: str,
        relative_path: str,
        destination: str | Path,
        *,
        expected_size: int | None = None,
        resume: bool = True,
        on_progress: Callable[[int, int | None], None] | None = None,
    ) -> int:
        endpoint = self._resource_endpoint(resource_type)
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.part")
        encoded_path = quote(relative_path, safe="/")
        existing_size = temporary.stat().st_size if resume and temporary.exists() else 0

        if expected_size is not None and existing_size == expected_size and existing_size > 0:
            temporary.replace(target)
            if on_progress:
                on_progress(existing_size, expected_size)
            return existing_size

        request_headers: dict[str, str] = {}
        if existing_size > 0:
            request_headers["Range"] = f"bytes={existing_size}-"

        try:
            with self._client.stream(
                "GET",
                f"/api/{endpoint}/{quote(resource_id, safe='')}/files/{encoded_path}",
                headers=request_headers,
            ) as response:
                if (
                    response.status_code == 416
                    and expected_size is not None
                    and existing_size == expected_size
                ):
                    temporary.replace(target)
                    return existing_size
                if response.is_error:
                    response.read()
                    self._ensure_success(response)

                append = response.status_code == 206 and existing_size > 0
                written = existing_size if append else 0
                mode = "ab" if append else "wb"

                content_length = response.headers.get("content-length")
                total = (
                    int(content_length) + written
                    if content_length and content_length.isdigit()
                    else expected_size
                )

                with temporary.open(mode) as handle:
                    for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                        if not chunk:
                            continue
                        handle.write(chunk)
                        written += len(chunk)
                        if on_progress:
                            on_progress(written, total)

            temporary.replace(target)
            return written
        except httpx.HTTPError as exc:
            raise YunZhaiError(f"下载文件失败：{exc}") from exc
        except OSError as exc:
            raise YunZhaiError(f"无法写入本地文件 {target}：{exc}") from exc

    def download_file(
        self,
        model_id: str,
        relative_path: str,
        destination: str | Path,
        *,
        expected_size: int | None = None,
        resume: bool = True,
        on_progress: Callable[[int, int | None], None] | None = None,
    ) -> int:
        return self._download_resource_file(
            "model",
            model_id,
            relative_path,
            destination,
            expected_size=expected_size,
            resume=resume,
            on_progress=on_progress,
        )

    def download_database_file(
        self,
        database_id: str,
        relative_path: str,
        destination: str | Path,
        *,
        expected_size: int | None = None,
        resume: bool = True,
        on_progress: Callable[[int, int | None], None] | None = None,
    ) -> int:
        return self._download_resource_file(
            "database",
            database_id,
            relative_path,
            destination,
            expected_size=expected_size,
            resume=resume,
            on_progress=on_progress,
        )

