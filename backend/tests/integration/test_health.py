from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from resolvr.api.app import create_app
from resolvr.settings import Settings

# Port 1 is never a PostgreSQL server.
UNREACHABLE_URL = "postgresql+psycopg://nobody:nothing@127.0.0.1:1/none"


async def test_live_and_ready_answer_ok(client: AsyncClient) -> None:
    for path in ("/v1/health/live", "/v1/health/ready"):
        response = await client.get(path)
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


async def test_ready_reports_a_database_that_is_down() -> None:
    app = create_app(
        Settings(database_url=SecretStr(UNREACHABLE_URL), web_origin="https://web.test")
    )
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        live = await client.get("/v1/health/live")
        ready = await client.get("/v1/health/ready")
    assert live.status_code == 200
    assert ready.status_code == 503
    assert ready.headers["content-type"] == "application/problem+json"
    assert ready.json()["code"] == "DATABASE_UNAVAILABLE"
