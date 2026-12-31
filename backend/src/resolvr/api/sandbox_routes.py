"""Opening a demo shop."""

from datetime import datetime
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from resolvr.api.problem_details import ProblemDetails
from resolvr.api.rate_limit import limit_new_sandboxes
from resolvr.api.session import set_session_cookie
from resolvr.api.stores import sandbox_store
from resolvr.application.ports.sandbox_store import SandboxStore
from resolvr.application.sandbox_session import open_sandbox

router = APIRouter(prefix="/sandboxes", tags=["sandboxes"])


class SandboxView(BaseModel):
    expires_at: datetime


@router.post(
    "",
    status_code=HTTPStatus.CREATED,
    dependencies=[Depends(limit_new_sandboxes)],
    responses={
        HTTPStatus.FORBIDDEN: {"model": ProblemDetails},
        HTTPStatus.TOO_MANY_REQUESTS: {"model": ProblemDetails},
    },
)
async def create_sandbox(
    request: Request,
    response: Response,
    store: Annotated[SandboxStore, Depends(sandbox_store)],
) -> SandboxView:
    opened = await open_sandbox(store)
    set_session_cookie(request, response, opened)
    return SandboxView(expires_at=opened.sandbox.expires_at)
