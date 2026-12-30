import logging

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from resolvr.api.problem_details import install_problem_details

PRIVATE_TEXT = "customer@example.test"


def _client() -> AsyncClient:
    app = FastAPI()
    install_problem_details(app)

    @app.get("/broken")
    async def _broken() -> None:  # pyright: ignore[reportUnusedFunction]
        raise RuntimeError(PRIVATE_TEXT)

    @app.get("/number")
    async def _number(value: int) -> int:  # pyright: ignore[reportUnusedFunction]
        return value

    transport = ASGITransport(app, raise_app_exceptions=False)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.parametrize(
    ("path", "status", "code"),
    [
        ("/missing", 404, "NOT_FOUND"),
        ("/number?value=x", 422, "INVALID_INPUT"),
        ("/broken", 500, "INTERNAL_ERROR"),
    ],
)
async def test_every_error_is_a_problem_with_a_code(path: str, status: int, code: str) -> None:
    async with _client() as client:
        response = await client.get(path)
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == code


async def test_an_unexpected_error_leaks_no_private_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG, logger="resolvr"):
        async with _client() as client:
            response = await client.get("/broken")
    assert PRIVATE_TEXT not in response.text
    assert PRIVATE_TEXT not in caplog.text
