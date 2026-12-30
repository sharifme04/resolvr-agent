"""Builds the web application and wires its parts together."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, nullcontext
from typing import Final

from fastapi import APIRouter, Depends, FastAPI

from resolvr.api import approval_routes, customer_routes, health_routes, sandbox_routes
from resolvr.api.origin_check import require_own_origin
from resolvr.api.problem_details import install_problem_details
from resolvr.infrastructure.database.engine import create_engine
from resolvr.infrastructure.payments.fake_provider import FakePaymentProvider
from resolvr.settings import Settings
from resolvr.worker.workers import job_handlers, running_workers

API_PREFIX: Final = "/v1"
ROUTE_GROUPS: Final = (health_routes, sandbox_routes, customer_routes, approval_routes)


def create_app(settings: Settings | None = None) -> FastAPI:
    # pyright cannot see that the environment supplies the required values.
    settings = settings or Settings()  # pyright: ignore[reportCallIssue]
    engine = create_engine(settings.database_url.get_secret_value())

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        handlers = job_handlers(engine, FakePaymentProvider(engine))
        workers = running_workers(engine, handlers) if settings.is_worker_enabled else nullcontext()
        async with workers:
            yield
        await engine.dispose()

    app = FastAPI(title="Resolvr", version="1", lifespan=lifespan)
    app.state.engine = engine
    app.state.settings = settings
    install_problem_details(app)
    versioned = APIRouter(prefix=API_PREFIX, dependencies=[Depends(require_own_origin)])
    for routes in ROUTE_GROUPS:
        versioned.include_router(routes.router)
    app.include_router(versioned)
    return app
