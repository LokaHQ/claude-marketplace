---
name: loka-setup-fastapi
description: Use when adding a FastAPI service on top of an existing Python repo — covers fastapi/uvicorn deps, a minimal app entrypoint, multi-stage Docker build with uv, and a docker-compose app service. Assumes the base Python project (uv, ruff, pre-commit) is already set up via loka-setup-python-repo.
---

# Setup FastAPI

## Overview

Layers a FastAPI + Uvicorn service onto an existing Python project. Containerized with a multi-stage Docker build using `uv` for fast, cached dependency installs, and orchestrated via `docker-compose`. For PostgreSQL + SQLAlchemy wiring, layer `setup-sqlalchemy-alembic` on top.

Prerequisite: `loka-setup-python-repo` has been run (or an equivalent `pyproject.toml` + `uv.lock` exists).

## File Checklist

- `pyproject.toml` — add `fastapi`, `uvicorn` to deps
- `Dockerfile` — multi-stage build with uv
- `.dockerignore`
- `docker-compose.yaml` — app service
- `app/main.py` — minimal FastAPI app

## Key Files

### `pyproject.toml` (additions)
Append to the existing `dependencies` list:
```toml
dependencies = [
    "fastapi>=0.136.1",
    "uvicorn>=0.46.0",
]
```

### `app/main.py`
```python
from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def read_root():
    return {"Hello": "World"}
```

### `Dockerfile`
Multi-stage: builder installs deps with uv cache mounts; app stage copies the venv.
```dockerfile
FROM python:3.13-slim AS builder

ENV UV_SYSTEM_PYTHON=1
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-dev
ADD . /app
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

FROM python:3.13-slim AS app

ENV PATH="/app/.venv/bin:$PATH"

WORKDIR /app

COPY --from=builder --chown=app:app /app /app

EXPOSE 8080

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
```

### `.dockerignore`
```
__pycache__
.venv
*.pyc
*.pyo
dist/
```

### `docker-compose.yaml`
```yaml
services:
  app:
    build: .
    ports:
      - 8080:8080
    volumes:
      - ./app:/app/app   # hot-reload in dev
```

Layer a `db` service (postgres) and `DATABASE_URL` wiring via `setup-sqlalchemy-alembic` when persistence is needed.

## Bootstrap Commands

```bash
uv add fastapi uvicorn
docker-compose up --build
```
