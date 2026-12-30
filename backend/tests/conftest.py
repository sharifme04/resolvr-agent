"""Shared fixtures. Tests use a real PostgreSQL, never a fake (guidelines §11)."""

import os
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.api.app import create_app
from resolvr.infrastructure.database.engine import create_engine
from resolvr.settings import Settings

BACKEND = Path(__file__).parent.parent
TEST_SERVER = "127.0.0.1:5433/resolvr_test"
APP_URL = f"postgresql+psycopg://resolvr_app:local-app@{TEST_SERVER}"
OWNER_URL = f"postgresql+psycopg://resolvr_owner:local-owner@{TEST_SERVER}"


@pytest.fixture(scope="session")
def migrated_database_url() -> str:
    os.environ["RESOLVR_OWNER_DATABASE_URL"] = OWNER_URL
    command.upgrade(Config(BACKEND / "alembic.ini"), "head")
    return APP_URL


@pytest.fixture
async def engine(migrated_database_url: str) -> AsyncGenerator[AsyncEngine]:
    engine = create_engine(migrated_database_url)
    yield engine
    await engine.dispose()


@pytest.fixture
async def client(migrated_database_url: str) -> AsyncGenerator[AsyncClient]:
    app = create_app(Settings(database_url=SecretStr(migrated_database_url)))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app), base_url="http://test") as client,
    ):
        yield client
