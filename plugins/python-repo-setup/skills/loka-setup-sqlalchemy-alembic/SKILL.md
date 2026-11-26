---
name: loka-setup-sqlalchemy-alembic
description: Use when adding PostgreSQL database connectivity to a FastAPI service — covers SQLAlchemy 2.0 engine/session setup, pydantic-settings config, Alembic migration scaffold, and docker-compose DATABASE_URL wiring.
---

# Setup SQLAlchemy + Alembic

## Overview

Wires PostgreSQL into a FastAPI app using SQLAlchemy 2.0 ORM with a session-per-request pattern, pydantic-settings for config, and Alembic for schema migrations. Alembic runs inside the Docker container — never directly on the host.

## Dependencies to Add

```bash
uv add alembic psycopg2-binary pydantic-settings sqlalchemy
```

## docker-compose wiring

Add `DATABASE_URL` to the `app` service environment and make it depend on `db`:
```yaml
services:
  app:
    # ...existing app config...
    depends_on:
      - db
    environment:
      DATABASE_URL: postgresql://postgres:postgres@db:5432/your_db
```

If a `db` service is not already present in `docker-compose.yaml`, add it along with the named volume:
```yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_DB: your_db
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
```

## Files

### `app/config.py`
```python
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str


def get_settings():
    return Settings()


settings = Settings()
```

### `app/db.py`
```python
import logging
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


engine = create_engine(settings.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=True, bind=engine)


def db_session() -> Session:
    """Database session generator."""
    try:
        db: Session = SessionLocal()
        yield db
    except SQLAlchemyError:
        logger.critical("DB is down", exc_info=True)
        raise
    finally:
        db.close()


DatabaseSession = Annotated[Session, Depends(db_session)]
```

Usage in routes: `def my_endpoint(db: DatabaseSession): ...`

### `app/models.py`
Empty file — add ORM models here as the project grows.

### `migrations/env.py`
```python
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

import app.models  # noqa: F401 — ensures models are registered
from app.config import get_settings
from app.db import Base

config = context.config
settings = get_settings()

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        {"sqlalchemy.url": settings.DATABASE_URL},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

### `alembic.ini` (key settings)
```ini
[alembic]
script_location = %(here)s/migrations
file_template = %%(year)d-%%(month).2d-%%(day).2d-%%(rev)s-%%(slug)s
prepend_sys_path = .
```

Generate full `alembic.ini` with: `alembic init migrations` (then replace `migrations/env.py` with the template above).

## Alembic Commands (always inside Docker)

```bash
# Create migration
docker-compose run app alembic revision --autogenerate -m "description"

# Apply
docker-compose run app alembic upgrade head

# Rollback one
docker-compose run app alembic downgrade -1

# Status
docker-compose run app alembic current
```

## Health Check Pattern (routes.py)

```python
@router.get("/health", response_model=APIHealthOut)
def healthcheck():
    try:
        with next(db_session()) as db:
            db.scalar(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        logger.exception("DB is down!")
        db_status = "down"
    return APIHealthOut(api="ok", db=db_status)
```
