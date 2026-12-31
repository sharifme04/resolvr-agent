FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS build
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy HF_HOME=/app/models
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
COPY migrations ./migrations
COPY alembic.ini ./
RUN uv sync --locked --no-dev --no-editable
# The embedding model is part of the image, so a start needs no download.
RUN .venv/bin/python -c "from resolvr.infrastructure.embeddings.e5_embedder import E5Embedder; E5Embedder()"

FROM python:3.12-slim-bookworm
WORKDIR /app
RUN useradd --system --no-create-home resolvr
COPY --from=build /app /app
ENV PATH=/app/.venv/bin:$PATH HF_HOME=/app/models HF_HUB_OFFLINE=1 \
    HF_HUB_DISABLE_TELEMETRY=1
USER resolvr
EXPOSE 8000
# One process: live updates and rate limits are kept in its memory. The proxy headers are
# trusted because only Caddy can reach this port.
CMD ["uvicorn", "--factory", "resolvr.api.app:create_app", "--host", "0.0.0.0", \
     "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log"]
