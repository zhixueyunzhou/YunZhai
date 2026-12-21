from __future__ import annotations

import re

_REPO_ID_PATTERN = re.compile(r"^[^/\s\\\x00-\x1f\x7f]+/[^/\s\\\x00-\x1f\x7f]+$")


def normalize_repo_id(value: str) -> str:
    normalized = value.strip().replace("\\", "/")
    normalized = re.sub(r"/{2,}", "/", normalized).strip("/")
    if (
        not normalized
        or len(normalized) > 200
        or not _REPO_ID_PATTERN.fullmatch(normalized)
        or any(segment in {".", ".."} for segment in normalized.split("/"))
    ):
        raise ValueError(
            "仓库 ID 必须使用“命名空间/仓库名”格式，例如 Qwen/Qwen3.5-0.8B"
        )
    return normalized


def normalize_repo_reference(value: str) -> str:
    normalized = value.strip().replace("\\", "/")
    normalized = re.sub(r"/{2,}", "/", normalized).strip("/")
    if not normalized:
        raise ValueError("仓库 ID 不能为空")
    return normalized
