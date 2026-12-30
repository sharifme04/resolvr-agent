"""Who is asking: the sandbox behind the session cookie."""

from http import HTTPStatus
from typing import Annotated, Final

from fastapi import Cookie, Depends, Request, Response

from resolvr.api.problem_details import ProblemError
from resolvr.api.stores import sandbox_store
from resolvr.application.ports.sandbox_store import SandboxStore
from resolvr.application.ports.unit_of_work import Actor, ActorKind
from resolvr.application.sandbox_session import OpenedSandbox, find_session_sandbox
from resolvr.domain.limits import SANDBOX_TTL
from resolvr.domain.sandbox import Sandbox

SESSION_COOKIE: Final = "resolvr_session"
# The demo has no staff accounts: the visitor plays this one (plan §10).
DEMO_STAFF: Final = Actor(ActorKind.STAFF, "demo_staff")


async def current_sandbox(
    store: Annotated[SandboxStore, Depends(sandbox_store)],
    session_token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> Sandbox:
    sandbox = await find_session_sandbox(store, session_token) if session_token else None
    if sandbox is None:
        raise ProblemError(HTTPStatus.UNAUTHORIZED, "SESSION_REQUIRED")
    return sandbox


CurrentSandbox = Annotated[Sandbox, Depends(current_sandbox)]


def set_session_cookie(request: Request, response: Response, opened: OpenedSandbox) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        opened.session_token,
        max_age=int(SANDBOX_TTL.total_seconds()),
        httponly=True,
        secure=request.app.state.settings.is_cookie_secure,
        samesite="lax",
    )
