from __future__ import annotations

from typing import Any

from pydantic import ValidationError
import pytest

from app.core.exceptions import ConflictError
from app.schemas.model import CreateModelRequest
from app.services.model_service import ModelService
from app.utils.model_identity import normalize_repo_id, repo_id_key


def model_document(
    *,
    name: str = "Qwen/Qwen3.5-0.8B",
    model_id: str = "model-1",
) -> dict[str, Any]:
    return {
        "id": model_id,
        "name": name,
        "source_folder": name.rsplit("/", 1)[-1],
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
    def __init__(self, existing: dict[str, Any] | None = None) -> None:
        self.existing = existing
        self.created: tuple[str, str, str] | None = None

    def get_model_by_name_key(self, name_key: str) -> dict[str, Any] | None:
        if self.existing and repo_id_key(self.existing["name"]) == name_key:
            return self.existing
        return None

    def create_model(
        self,
        name: str,
        source_folder: str,
        bucket: str,
    ) -> dict[str, Any]:
        self.created = (name, source_folder, bucket)
        return model_document(name=name)


class FakeStorage:
    bucket = "yunzhai"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (r"Qwen\Qwen3.5-0.8B", "Qwen/Qwen3.5-0.8B"),
        ("Qwen//Qwen3.5-0.8B", "Qwen/Qwen3.5-0.8B"),
        (" deepseek-ai/DeepSeek-R1 ", "deepseek-ai/DeepSeek-R1"),
    ],
)
def test_normalize_repo_id_accepts_hf_style(raw: str, expected: str) -> None:
    assert normalize_repo_id(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["Qwen3.5-0.8B", "Qwen/sub/model", "Qwen/model name", "../Qwen/model"],
)
def test_normalize_repo_id_rejects_invalid_values(raw: str) -> None:
    with pytest.raises(ValueError, match="命名空间/仓库名"):
        normalize_repo_id(raw)


def test_create_model_request_normalizes_repo_id() -> None:
    payload = CreateModelRequest(name=r"Qwen\Qwen3.5-0.8B")

    assert payload.name == "Qwen/Qwen3.5-0.8B"


def test_create_model_request_rejects_missing_namespace() -> None:
    with pytest.raises(ValidationError, match="命名空间/仓库名"):
        CreateModelRequest(name="Qwen3.5-0.8B")


def test_service_defaults_source_folder_and_uses_repo_id() -> None:
    repository = FakeRepository()
    service = ModelService(repository, FakeStorage())

    response = service.create_model(
        CreateModelRequest(name=r"Qwen\Qwen3.5-0.8B")
    )

    assert response.name == "Qwen/Qwen3.5-0.8B"
    assert repository.created == (
        "Qwen/Qwen3.5-0.8B",
        "Qwen3.5-0.8B",
        "yunzhai",
    )


def test_service_rejects_duplicate_repository_name() -> None:
    repository = FakeRepository(
        existing=model_document(name="Qwen/Qwen3.5-0.8B", model_id="existing")
    )
    service = ModelService(repository, FakeStorage())

    with pytest.raises(ConflictError, match="仓库名称已存在"):
        service.create_model(CreateModelRequest(name="qwen/qwen3.5-0.8b"))

    assert repository.created is None
