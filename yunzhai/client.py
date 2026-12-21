from __future__ import annotations

import mimetypes
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from .naming import normalize_repo_id, normalize_repo_reference

DEFAULT_ENDPOINT = "http://127.0.0.1:8000"
DEFAULT_TIMEOUT = 300.0


class _ProgressFile:
    def __init__(
        self,
        handle: Any,
        total: int | None,
        on_progress: Callable[[int, int | None], None],
    ) -> None:
        self._handle = handle
        self._total = total
        self._on_progress = on_progress

    def read(self, size: int = -1) -> bytes:
        chunk = self._handle.read(size)
        if chunk:
            self._on_progress(int(self._handle.tell()), self._total)
        return chunk

    def __getattr__(self, name: str) -> Any:
        return getattr(self._handle, name)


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

    def __enter__(self) -> YunZhaiClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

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

    def status(self) -> dict[str, Any]:
        return self._request_json("GET", "/api/health")

    def list_models(self) -> list[ModelInfo]:
        payload = self._request_json("GET", "/api/models")
        items = payload.get("items")
        if not isinstance(items, list):
            raise YunZhaiError("模型列表格式不正确")
        return [ModelInfo.from_payload(item) for item in items if isinstance(item, dict)]

    def resolve_model(self, reference: str) -> ModelInfo:
        normalized = reference.strip()
        if not normalized:
            raise YunZhaiError("模型 ID 或名称不能为空")

        models = self.list_models()
        for model in models:
            if model.id == normalized:
                return model

        try:
            normalized_reference = normalize_repo_reference(normalized)
        except ValueError as exc:
            raise YunZhaiError(str(exc)) from exc

        matches = [
            model
            for model in models
            if normalize_repo_reference(model.name).casefold()
            == normalized_reference.casefold()
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            ids = "、".join(model.id for model in matches)
            raise YunZhaiError(
                f"仓库名称“{normalized}”存在多个匹配，请先整理重复记录：{ids}"
            )

        raise YunZhaiError(f"未找到模型：{normalized}")

    def get_model(self, reference: str) -> ModelDetails:
        model = self.resolve_model(reference)
        payload = self._request_json(
            "GET",
            f"/api/models/{quote(model.id, safe='')}",
        )
        files = payload.get("files")
        file_items = (
            tuple(ModelFile.from_payload(item) for item in files if isinstance(item, dict))
            if isinstance(files, list)
            else ()
        )
        return ModelDetails(
            model=ModelInfo.from_payload(payload),
            files=file_items,
        )

    def create_model(self, name: str, source_folder: str) -> ModelInfo:
        try:
            normalized_name = normalize_repo_id(name)
        except ValueError as exc:
            raise YunZhaiError(str(exc)) from exc
        payload = self._request_json(
            "POST",
            "/api/models",
            json={"name": normalized_name, "source_folder": source_folder},
        )
        return ModelInfo.from_payload(payload)

    def rename_model(self, reference: str, new_name: str) -> ModelInfo:
        model = self.resolve_model(reference)
        try:
            normalized_name = normalize_repo_id(new_name)
        except ValueError as exc:
            raise YunZhaiError(str(exc)) from exc
        payload = self._request_json(
            "PATCH",
            f"/api/models/{quote(model.id, safe='')}",
            json={"name": normalized_name},
        )
        return ModelInfo.from_payload(payload)

    def upload_file(
        self,
        model_id: str,
        local_path: Path,
        relative_path: str,
        *,
        on_progress: Callable[[int, int | None], None] | None = None,
    ) -> ModelInfo | None:
        path = Path(local_path)
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"

        try:
            total_bytes = path.stat().st_size
            with path.open("rb") as handle:
                file_object: Any = (
                    _ProgressFile(handle, total_bytes, on_progress)
                    if on_progress is not None
                    else handle
                )
                payload = self._request_json(
                    "POST",
                    f"/api/models/{quote(model_id, safe='')}/files",
                    data={"relative_path": relative_path},
                    files={"file": (path.name, file_object, content_type)},
                )
        except OSError as exc:
            raise YunZhaiError(f"无法读取本地文件 {path}：{exc}") from exc

        model_payload = payload.get("model")
        if isinstance(model_payload, dict):
            return ModelInfo.from_payload(model_payload)
        return None

    def complete_model(self, model_id: str) -> ModelInfo:
        payload = self._request_json(
            "POST",
            f"/api/models/{quote(model_id, safe='')}/complete",
        )
        return ModelInfo.from_payload(payload)

    def fail_model(self, model_id: str, reason: str) -> ModelInfo:
        payload = self._request_json(
            "POST",
            f"/api/models/{quote(model_id, safe='')}/fail",
            params={"reason": reason},
        )
        return ModelInfo.from_payload(payload)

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
                f"/api/models/{quote(model_id, safe='')}/files/{encoded_path}",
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

