from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

logger = logging.getLogger("yunzhai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    repository = app.state.repository
    database_repository = getattr(app.state, "database_repository", None)
    storage = app.state.storage

    try:
        repository.initialize()
    except Exception:
        logger.exception("MongoDB 初始化失败，服务仍会启动并在请求时返回具体错误")

    if database_repository is not None and database_repository is not repository:
        try:
            database_repository.initialize()
        except Exception:
            logger.exception("MongoDB 数据库仓库初始化失败，服务仍会启动并在请求时返回具体错误")

    try:
        storage.ensure_bucket()
    except Exception:
        logger.exception("RustFS 存储桶初始化失败，服务仍会启动并在请求时返回具体错误")

    yield

    try:
        try:
            if database_repository is not None and database_repository is not repository:
                database_repository.close()
        finally:
            repository.close()
    finally:
        storage.close()
