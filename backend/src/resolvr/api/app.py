"""Builds the web application and wires its parts together."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Final

from fastapi import APIRouter, FastAPI

from resolvr.api import health_routes
from resolvr.api.problem_details import install_problem_details
from resolvr.infrastructure.database.engine import create_engine
from resolvr.settings import Settings

API_PREFIX: Final = "/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    # pyright cannot see that the environment supplies the required values.
    settings = settings or Settings()  # pyright: ignore[reportCallIssue]
    engine = create_engine(settings.database_url.get_secret_value())

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        yield
        await engine.dispose()

    app = FastAPI(title="Resolvr", version="1", lifespan=lifespan)
    app.state.engine = engine
    install_problem_details(app)
    versioned = APIRouter(prefix=API_PREFIX)
    versioned.include_router(health_routes.router)
    app.include_router(versioned)
    return app
