"""Shared fixtures. Tests use a real PostgreSQL, never a fake (guidelines §11)."""

import os
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import create_engine as create_sync_engine
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.api.app import create_app
from resolvr.infrastructure.database.engine import create_engine
from resolvr.settings import Settings

BACKEND = Path(__file__).parent.parent
TEST_SERVER = "127.0.0.1:5433/resolvr_test"
APP_URL = f"postgresql+psycopg://resolvr_app:local-app@{TEST_SERVER}"
OWNER_URL = f"postgresql+psycopg://resolvr_owner:local-owner@{TEST_SERVER}"
WEB_ORIGIN = "https://web.test"


# Tests must not depend on what a developer keeps in backend/.env.
Settings.model_config["env_file"] = None


@pytest.fixture(scope="session")
def migrated_database_url() -> str:
    os.environ["RESOLVR_OWNER_DATABASE_URL"] = OWNER_URL
    command.upgrade(Config(BACKEND / "alembic.ini"), "head")
    owner = create_sync_engine(OWNER_URL)
    with owner.begin() as connection:
        connection.execute(text("TRUNCATE sandboxes, fake_provider_payments CASCADE"))
    owner.dispose()
    return APP_URL


@pytest.fixture
async def engine(migrated_database_url: str) -> AsyncGenerator[AsyncEngine]:
    engine = create_engine(migrated_database_url)
    yield engine
    await engine.dispose()


@pytest.fixture
async def owner_engine(migrated_database_url: str) -> AsyncGenerator[AsyncEngine]:
    """Sees every sandbox. For arranging and inspecting only, never for the app."""
    assert migrated_database_url
    engine = create_engine(OWNER_URL)
    yield engine
    await engine.dispose()


@pytest.fixture
async def client(migrated_database_url: str) -> AsyncGenerator[AsyncClient]:
    app = create_app(
        Settings(
            database_url=SecretStr(migrated_database_url),
            web_origin=WEB_ORIGIN,
            is_worker_enabled=False,
        )
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app), base_url="https://api.test") as client,
    ):
        yield client
