---
name: loka-setup-test-scaffold
description: Use when setting up the initial test infrastructure for a FastAPI + SQLAlchemy service — covers testcontainers-based postgres fixture, session-scoped TestClient, schema lifecycle, and the correct pytest invocation with uv.
---

# Setup Test Scaffold

## Overview

Integration test scaffold using `testcontainers` for a real isolated PostgreSQL instance per test session. Avoids mocking the database — tests run against actual Postgres, matching production behavior.

## Dependencies to Add

```bash
uv add --group dev httpx pytest "testcontainers[postgres]"
```

## Files

### `tests/conftest.py`
```python
import os

import pytest
from fastapi.testclient import TestClient
from testcontainers.postgres import PostgresContainer


@pytest.fixture(scope="session")
def db():
    with PostgresContainer("postgres:17", port=5432, dbname="test_db") as postgres:
        username = postgres.username
        password = postgres.password
        host = postgres.get_container_host_ip()
        port = postgres.get_exposed_port(5432)
        dbname = postgres.dbname
        os.environ["DATABASE_URL"] = (
            f"postgresql://{username}:{password}@{host}:{port}/{dbname}"
        )
        yield postgres


@pytest.fixture(scope="session")
def client(db):
    from app.db import Base, engine
    from app.main import app

    Base.metadata.create_all(engine)

    yield TestClient(app)

    Base.metadata.drop_all(engine)
```

**Why session-scoped:** Container startup is expensive (~2s). One container per session is the right tradeoff for a PoC.

### `tests/e2e/test_e2e.py`
```python
from fastapi.testclient import TestClient


def test_e2e(client: TestClient):
    # placeholder — replace with real tests
    response = client.get("/health")
    assert response.status_code == 200
```

### `tests/e2e/__init__.py`
Empty — needed for pytest to discover the package.

## Running Tests

```bash
# Correct — adds project root to sys.path
uv run python -m pytest

# With output
uv run python -m pytest -v -s
```

**Never use `uv run pytest` directly** — it fails with an import error on the local `app` package because the project root is not added to `sys.path`.

## Common Issue: Port Mapping Error

```
ConnectionError: Port mapping for container XXXXXX and port XXXX is not available
```

This is transient resource contention from testcontainers. **Retry the command** — resolves 99% of the time on the next attempt.

## Fixture Dependency Chain

```
db (session) → starts PostgresContainer, sets DATABASE_URL env var
    └── client (session) → creates schema, yields TestClient, drops schema
```

Tests that need the client declare `client: TestClient` as a parameter — pytest resolves the chain automatically.
