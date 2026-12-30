"""Refuses changes that another website starts in a visitor's browser (plan §10)."""

from http import HTTPStatus
from typing import Final

from fastapi import Request

from resolvr.api.problem_details import ProblemError

READING_METHODS: Final = frozenset({"GET", "HEAD", "OPTIONS"})


async def require_own_origin(request: Request) -> None:
    if request.method in READING_METHODS:
        return
    # Browsers always send Origin with a change. Without it the caller is a program,
    # which holds no visitor's cookie to misuse.
    origin = request.headers.get("origin")
    if origin is not None and origin != request.app.state.settings.web_origin:
        raise ProblemError(HTTPStatus.FORBIDDEN, "ORIGIN_NOT_ALLOWED")
