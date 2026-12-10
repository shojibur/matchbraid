# MatchBraid API (synthetic mode). No GRID data is copied into or mounted in this image.
FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.13-slim
RUN useradd --uid 10001 --no-create-home matchbraid && mkdir -m 0700 /data && chown matchbraid /data
COPY --from=build /app/.venv /app/.venv
# The container listens on all interfaces only inside its network; compose publishes it on host loopback.
ENV PATH=/app/.venv/bin:$PATH \
    MATCHBRAID_APP_DB=/data/matchbraid.sqlite \
    MATCHBRAID_API_HOST=0.0.0.0 \
    MATCHBRAID_BIND_ALL_INTERFACES=true \
    MATCHBRAID_DATA_MODE=synthetic \
    MATCHBRAID_AI_PROVIDER=disabled
USER matchbraid
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/ready', timeout=2)"]
CMD ["matchbraid-api"]
