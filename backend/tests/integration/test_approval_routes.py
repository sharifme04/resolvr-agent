from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.record_refund import RefundOrigin
from resolvr.application.request_refund import OrderAddress, request_refund
from resolvr.infrastructure.database.unit_of_work import unit_of_work_opener
from tests.support.shop import AGENT, accepted


@pytest.fixture
async def approval(
    client: AsyncClient, engine: AsyncEngine, owner_engine: AsyncEngine
) -> dict[str, object]:
    """Tanvir's smart watch refund, waiting in the visitor's own sandbox."""
    await client.post("/v1/sandboxes")
    customers = (await client.get("/v1/customers")).json()["items"]
    customer_id = next(UUID(c["id"]) for c in customers if c["name"] == "Tanvir Hasan")
    query = text("""
        SELECT orders.sandbox_id, orders.number, order_lines.id AS line_id
        FROM orders JOIN order_lines ON order_lines.order_id = orders.id
        WHERE customer_id = :customer_id AND title = 'Smart watch'
    """)
    async with owner_engine.connect() as connection:
        order = (await connection.execute(query, {"customer_id": customer_id})).one()
    address = OrderAddress(order.sandbox_id, customer_id, order.number)
    origin = RefundOrigin(AGENT, "The screen is dead", uuid4().hex)
    opener = unit_of_work_opener(engine)
    accepted(await request_refund(opener, address, {order.line_id: 1}, origin))
    (listed,) = (await client.get("/v1/staff/approvals")).json()["items"]
    return listed


async def test_staff_see_what_they_decide_about(approval: dict[str, object]) -> None:
    assert approval["customer_name"] == "Tanvir Hasan"
    assert approval["amount_minor"] == 890_000
    assert approval["reason"] == "The screen is dead"
    assert approval["cause"] == "above_auto_limit"
    assert approval["lines"] == [{"title": "Smart watch", "quantity": 1, "amount_minor": 890_000}]


async def test_a_decision_is_final(client: AsyncClient, approval: dict[str, object]) -> None:
    path = f"/v1/staff/approvals/{approval['id']}/decision"
    first = await client.post(path, json={"decision": "approve"})
    assert (first.status_code, first.json()) == (200, {"refund_status": "approved"})
    second = await client.post(path, json={"decision": "reject"})
    assert (second.status_code, second.json()["code"]) == (409, "ALREADY_DECIDED")
    assert (await client.get("/v1/staff/approvals")).json() == {"items": []}


async def test_another_visitor_cannot_see_or_decide(
    client: AsyncClient, approval: dict[str, object]
) -> None:
    await client.post("/v1/sandboxes")
    assert (await client.get("/v1/staff/approvals")).json() == {"items": []}
    path = f"/v1/staff/approvals/{approval['id']}/decision"
    response = await client.post(path, json={"decision": "approve"})
    assert (response.status_code, response.json()["code"]) == (404, "APPROVAL_NOT_FOUND")


@pytest.mark.parametrize(
    "body", [{}, {"decision": "maybe"}, {"decision": "reject", "note": "x" * 501}]
)
async def test_a_bad_decision_is_refused(
    client: AsyncClient, approval: dict[str, object], body: dict[str, str]
) -> None:
    response = await client.post(f"/v1/staff/approvals/{approval['id']}/decision", json=body)
    assert (response.status_code, response.json()["code"]) == (422, "INVALID_INPUT")
