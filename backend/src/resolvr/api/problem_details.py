"""Errors as RFC 9457 `application/problem+json`, with a stable `code`."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


class ProblemDetails(BaseModel):
    title: str
    status: int
    code: str


class ProblemError(Exception):
    """Raised by a route to answer with a problem document."""

    def __init__(self, status: HTTPStatus, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


def problem_response(status: HTTPStatus, code: str) -> JSONResponse:
    problem = ProblemDetails(title=status.phrase, status=status, code=code)
    return JSONResponse(
        problem.model_dump(), status_code=status, media_type="application/problem+json"
    )


async def _answer_problem(_: Request, error: Exception) -> JSONResponse:
    if isinstance(error, ProblemError):
        return problem_response(error.status, error.code)
    if isinstance(error, RequestValidationError):
        return problem_response(HTTPStatus.UNPROCESSABLE_ENTITY, "INVALID_INPUT")
    if isinstance(error, HTTPException):
        status = HTTPStatus(error.status_code)
        return problem_response(status, status.name)
    # The type only: an exception's text can hold private values.
    logger.error("unexpected_error type=%s", type(error).__name__)
    return problem_response(HTTPStatus.INTERNAL_SERVER_ERROR, "INTERNAL_ERROR")


def install_problem_details(app: FastAPI) -> None:
    for error_type in (ProblemError, RequestValidationError, HTTPException, Exception):
        app.add_exception_handler(error_type, _answer_problem)
