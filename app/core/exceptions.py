from __future__ import annotations

from starlette import status


class AppError(Exception):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    default_detail = "服务内部错误"

    def __init__(
        self,
        detail: str | None = None,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.detail = detail if detail is not None else self.default_detail
        self.headers = headers
        super().__init__(self.detail)


class BadRequestError(AppError):
    status_code = status.HTTP_400_BAD_REQUEST


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND


class MongoUnavailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "MongoDB 暂时不可用，请检查数据库连接"


class StorageUnavailableError(AppError):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "RustFS 暂时不可用，请检查对象存储连接"


class RangeNotSatisfiableError(AppError):
    status_code = status.HTTP_416_RANGE_NOT_SATISFIABLE
    default_detail = "下载范围无效"

    def __init__(self, total_size: int) -> None:
        super().__init__(headers={"Content-Range": f"bytes */{total_size}"})


class ConfigWriteError(AppError):
    default_detail = "写入 .env 配置文件失败"
