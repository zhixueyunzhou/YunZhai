# 基础镜像使用官方名称，由 Docker daemon 的 registry-mirrors 自动加速
ARG NODE_IMAGE=node:22-alpine
ARG PYTHON_IMAGE=python:3.12-slim
ARG NPM_REGISTRY=https://registry.npmmirror.com
ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple

FROM ${NODE_IMAGE} AS frontend-builder

ARG NPM_REGISTRY
ENV NPM_CONFIG_REGISTRY=${NPM_REGISTRY} \
    NPM_CONFIG_REPLACE_REGISTRY_HOST=always

WORKDIR /workspace/ui

COPY ui/package.json ui/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY ui/index.html ui/vite.config.ts ui/tsconfig.json \
     ui/tsconfig.app.json ui/tsconfig.node.json ui/env.d.ts ./
COPY ui/public ./public
COPY ui/src ./src
RUN npm run build


FROM ${PYTHON_IMAGE} AS python-builder

ARG PIP_INDEX_URL
ENV PIP_INDEX_URL=${PIP_INDEX_URL} \
    PIP_DISABLE_PIP_VERSION_CHECK=1

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /workspace

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev --group server


FROM ${PYTHON_IMAGE} AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:${PATH}" \
    YUNZHAI_ENV_FILE=/config/.env

WORKDIR /app

RUN groupadd --system --gid 10001 yunzhai \
    && useradd --system --uid 10001 --gid yunzhai \
       --home-dir /app --shell /usr/sbin/nologin yunzhai \
    && mkdir -p /app/ui /config \
    && chown -R yunzhai:yunzhai /app /config

COPY --from=python-builder /opt/venv /opt/venv
COPY --chown=yunzhai:yunzhai app ./app
COPY --from=frontend-builder --chown=yunzhai:yunzhai /workspace/ui/dist ./ui/dist

USER yunzhai

EXPOSE 8000
VOLUME ["/config"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
