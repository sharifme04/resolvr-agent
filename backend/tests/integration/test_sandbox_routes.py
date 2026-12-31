from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

COOKIE = "resolvr_session"


async def test_opening_a_sandbox_sets_a_protected_cookie(client: AsyncClient) -> None:
    response = await client.post("/v1/sandboxes")
    assert response.status_code == 201
    attributes = response.headers["set-cookie"].lower()
    for expected in ("httponly", "secure", "samesite=lax", "path=/", "max-age=86400"):
        assert expected in attributes
    expires_at = datetime.fromisoformat(response.json()["expires_at"])
    assert abs(expires_at - datetime.now(UTC) - timedelta(hours=24)) < timedelta(minutes=1)


async def test_the_session_token_is_never_stored_or_returned(
    client: AsyncClient, owner_engine: AsyncEngine
) -> None:
    response = await client.post("/v1/sandboxes")
    token = response.cookies[COOKIE]
    assert token not in response.text
    async with owner_engine.connect() as connection:
        hashes = await connection.scalars(text("SELECT session_token_hash FROM sandboxes"))
    assert token.encode() not in set(hashes)


async def test_a_visitor_sees_the_customers_of_their_own_sandbox(client: AsyncClient) -> None:
    await client.post("/v1/sandboxes")
    first = (await client.get("/v1/customers")).json()["items"]
    await client.post("/v1/sandboxes")
    second = (await client.get("/v1/customers")).json()["items"]

    names = [
        "Farhana Akter",
        "Imran Chowdhury",
        "Lena Hoffmann",
        "Nadia Rahman",
        "Tanvir Hasan",
    ]
    assert [customer["name"] for customer in first] == names
    assert [customer["name"] for customer in second] == names
    assert not {c["id"] for c in first} & {c["id"] for c in second}
    assert set(first[0]) == {"id", "name", "language"}


@pytest.mark.parametrize("cookie", [None, "", "not-a-real-token"])
async def test_customers_need_a_session(client: AsyncClient, cookie: str | None) -> None:
    headers = {} if cookie is None else {"cookie": f"{COOKIE}={cookie}"}
    response = await client.get("/v1/customers", headers=headers)
    assert response.status_code == 401
    assert response.json()["code"] == "SESSION_REQUIRED"


async def test_an_expired_sandbox_opens_nothing(
    client: AsyncClient, owner_engine: AsyncEngine
) -> None:
    await client.post("/v1/sandboxes")
    async with owner_engine.begin() as connection:
        await connection.execute(
            text("UPDATE sandboxes SET created_at = now() - interval '2 days', expires_at = now()")
        )
    assert (await client.get("/v1/customers")).status_code == 401


@pytest.mark.parametrize(
    ("origin", "status"),
    [("https://web.test", 201), ("https://evil.test", 403), ("null", 403), (None, 201)],
)
async def test_only_the_web_app_s_origin_may_change_something(
    client: AsyncClient, origin: str | None, status: int
) -> None:
    headers = {} if origin is None else {"origin": origin}
    response = await client.post("/v1/sandboxes", headers=headers)
    assert response.status_code == status
    if status == 403:
        assert response.json()["code"] == "ORIGIN_NOT_ALLOWED"
        assert "set-cookie" not in response.headers


async def test_one_address_can_open_only_so_many_shops(client: AsyncClient) -> None:
    answers = [await client.post("/v1/sandboxes") for _ in range(11)]
    assert [answer.status_code for answer in answers] == [201] * 10 + [429]
    assert answers[-1].json()["code"] == "TOO_MANY_REQUESTS"
