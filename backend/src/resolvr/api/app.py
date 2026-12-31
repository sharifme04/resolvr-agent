"""Builds the web application and wires its parts together."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Final

from fastapi import APIRouter, Depends, FastAPI

from resolvr.api import (
    approval_routes,
    conversation_routes,
    customer_routes,
    health_routes,
    sandbox_routes,
    staff_routes,
)
from resolvr.api.background import BuildJobHandlers, build_job_handlers
from resolvr.api.origin_check import require_own_origin
from resolvr.api.problem_details import install_problem_details
from resolvr.api.rate_limit import RateLimit, limit_changes
from resolvr.infrastructure.database.engine import create_engine
from resolvr.infrastructure.live_updates import LiveUpdateHub
from resolvr.settings import Settings
from resolvr.worker.workers import running_workers

API_PREFIX: Final = "/v1"
MINUTE_SECONDS: Final = 60
HOUR_SECONDS: Final = 3_600
ROUTE_GROUPS: Final = (
    health_routes,
    sandbox_routes,
    customer_routes,
    conversation_routes,
    staff_routes,
    approval_routes,
)


def create_app(
    settings: Settings | None = None, build_handlers: BuildJobHandlers = build_job_handlers
) -> FastAPI:
    # pyright cannot see that the environment supplies the required values.
    settings = settings or Settings()  # pyright: ignore[reportCallIssue]
    engine = create_engine(settings.database_url.get_secret_value())
    live_updates = LiveUpdateHub()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        if settings.is_worker_enabled:
            # In a thread: loading the embedding model takes a moment.
            handlers = await asyncio.to_thread(build_handlers, settings, engine, live_updates)
            async with running_workers(engine, handlers):
                yield
        else:
            yield
        await engine.dispose()

    app = FastAPI(title="Resolvr", version="1", lifespan=lifespan)
    app.state.engine = engine
    app.state.live_updates = live_updates
    app.state.settings = settings
    app.state.sandbox_limit = RateLimit(settings.sandboxes_per_hour, HOUR_SECONDS)
    app.state.change_limit = RateLimit(settings.changes_per_minute, MINUTE_SECONDS)
    install_problem_details(app)
    guards = [Depends(require_own_origin), Depends(limit_changes)]
    versioned = APIRouter(prefix=API_PREFIX, dependencies=guards)
    for routes in ROUTE_GROUPS:
        versioned.include_router(routes.router)
    app.include_router(versioned)
    return app
