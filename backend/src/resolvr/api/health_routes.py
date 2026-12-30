"""Health checks: `live` means the process runs, `ready` means it can do its work."""

from http import HTTPStatus
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from resolvr.api.problem_details import ProblemDetails, ProblemError
from resolvr.infrastructure.database.readiness import is_database_ready

router = APIRouter(prefix="/health", tags=["health"])


class HealthStatus(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/live")
async def read_liveness() -> HealthStatus:
    return HealthStatus()


@router.get("/ready", responses={HTTPStatus.SERVICE_UNAVAILABLE: {"model": ProblemDetails}})
async def read_readiness(request: Request) -> HealthStatus:
    if not await is_database_ready(request.app.state.engine):
        raise ProblemError(HTTPStatus.SERVICE_UNAVAILABLE, "DATABASE_UNAVAILABLE")
    return HealthStatus()
