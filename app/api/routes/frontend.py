from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from app.core.exceptions import NotFoundError

router = APIRouter(include_in_schema=False)


@router.get("/{full_path:path}", response_class=FileResponse)
async def serve_frontend(
    full_path: str,
    request: Request,
) -> FileResponse:
    if full_path == "api" or full_path.startswith("api/"):
        raise NotFoundError("接口不存在")

    frontend_dist: Path = request.app.state.frontend_dist
    index_file = frontend_dist / "index.html"
    if not index_file.is_file():
        raise NotFoundError(
            "前端尚未构建，请在 ui 目录运行 npm run build"
        )

    if full_path:
        candidate = (frontend_dist / full_path).resolve()
        if candidate.is_relative_to(frontend_dist.resolve()) and candidate.is_file():
            return FileResponse(candidate)

    return FileResponse(index_file)
