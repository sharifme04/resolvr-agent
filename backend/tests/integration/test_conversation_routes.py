"""The customer's side of a conversation over HTTP."""

from uuid import uuid4

import pytest
from httpx import AsyncClient, Response

from resolvr.domain.limits import MESSAGE_MAX_CHARS, SANDBOX_MAX_MESSAGES


@pytest.fixture
async def path(client: AsyncClient) -> str:
    """A new conversation of the sandbox's first customer."""
    await client.post("/v1/sandboxes")
    customers = (await client.get("/v1/customers")).json()["items"]
    body = {"customer_id": customers[0]["id"]}
    started = await client.post("/v1/conversations", json=body)
    assert started.status_code == 201
    return f"/v1/conversations/{started.json()['id']}"


async def _send(client: AsyncClient, path: str, body: str, message_id: str = "") -> Response:
    message = {"id": message_id or str(uuid4()), "body": body}
    return await client.post(f"{path}/messages", json=message)


async def test_a_message_sent_twice_is_stored_once(client: AsyncClient, path: str) -> None:
    message_id = str(uuid4())
    for _ in range(2):
        assert (await _send(client, path, "  Where is my order?  ", message_id)).status_code == 202
    conversation = (await client.get(path)).json()
    assert [message["body"] for message in conversation["messages"]] == ["Where is my order?"]
    assert (conversation["status"], conversation["is_agent_working"]) == ("with_agent", True)


@pytest.mark.parametrize("body", ["", "   ", "x" * (MESSAGE_MAX_CHARS + 1)])
async def test_an_empty_or_huge_message_is_refused(
    client: AsyncClient, path: str, body: str
) -> None:
    assert (await _send(client, path, body)).status_code == 422


async def test_a_sandbox_has_a_limited_number_of_messages(client: AsyncClient, path: str) -> None:
    for _ in range(SANDBOX_MAX_MESSAGES):
        assert (await _send(client, path, "Hello")).status_code == 202
    refused = await _send(client, path, "Hello")
    assert (refused.status_code, refused.json()["code"]) == (429, "MESSAGE_LIMIT_REACHED")


async def test_br_15_another_sandbox_cannot_see_or_write(client: AsyncClient, path: str) -> None:
    client.cookies.clear()
    assert (await client.get(path)).status_code == 401
    await client.post("/v1/sandboxes")
    assert (await client.get(path)).status_code == 404
    assert (await client.get(f"{path}/events")).status_code == 404
    assert (await _send(client, path, "Hello")).status_code == 404


async def test_an_unknown_customer_starts_nothing(client: AsyncClient, path: str) -> None:
    del path
    body = {"customer_id": str(uuid4())}
    refused = await client.post("/v1/conversations", json=body)
    assert (refused.status_code, refused.json()["code"]) == (404, "CUSTOMER_NOT_FOUND")


async def test_staff_answer_over_http(client: AsyncClient, path: str) -> None:
    staff = path.replace("/v1/", "/v1/staff/")
    message = {"id": str(uuid4()), "body": "How can I help?"}
    refused = await client.post(f"{staff}/messages", json=message)
    assert (refused.status_code, refused.json()["code"]) == (409, "CONVERSATION_NOT_WITH_STAFF")
    taken = await client.post(f"{staff}/status", json={"status": "with_staff"})
    assert taken.status_code == 202
    assert (await client.post(f"{staff}/messages", json=message)).status_code == 202
    [entry] = (await client.get("/v1/staff/conversations")).json()["items"]
    assert (entry["last_message"], entry["status"]) == ("How can I help?", "with_staff")
    assert (await client.get(f"{staff}/runs")).json() == {"items": []}
    assert (await client.get("/v1/staff/metrics")).json()["conversations"] == 0


async def test_br_15_staff_of_another_sandbox_find_nothing(client: AsyncClient, path: str) -> None:
    staff = path.replace("/v1/", "/v1/staff/")
    await client.post("/v1/sandboxes")
    assert (await client.get("/v1/staff/conversations")).json() == {"items": []}
    taken = await client.post(f"{staff}/status", json={"status": "with_staff"})
    assert taken.status_code == 404
