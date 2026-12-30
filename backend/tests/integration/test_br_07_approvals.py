"""BR-07: only staff approve or reject, once, and the rules are checked again."""

import asyncio
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.decide_approval import (
    Decision,
    DecisionProblem,
    StaffDecision,
    decide_approval,
)
from resolvr.application.ports.unit_of_work import Actor, ActorKind
from resolvr.domain.refund import RefundStatus, Refusal
from resolvr.domain.shop import Order
from resolvr.infrastructure.database.unit_of_work import unit_of_work_opener
from tests.support.shop import TestShop, accepted, open_shop, sample_order

STAFF = Actor(ActorKind.STAFF, "staff-1")


async def _waiting(engine: AsyncEngine) -> tuple[TestShop, Order, UUID]:
    order = sample_order(paid_minor=890_000)
    shop = await open_shop(engine, order)
    accepted(await shop.refund(order))
    (approval_id,) = await shop.values("SELECT id FROM approvals")
    assert isinstance(approval_id, UUID)
    return shop, order, approval_id


async def _decide(
    shop: TestShop, approval_id: UUID, decision: Decision
) -> RefundStatus | DecisionProblem | Refusal:
    opener = unit_of_work_opener(shop.engine)
    answer = StaffDecision(decision, STAFF, "checked")
    return await decide_approval(opener, shop.sandbox_id, approval_id, answer)


@pytest.mark.parametrize(
    ("decision", "status", "jobs"),
    [(Decision.APPROVE, "approved", 1), (Decision.REJECT, "rejected", 0)],
)
async def test_br_07_a_decision_changes_the_refund(
    engine: AsyncEngine, decision: Decision, status: str, jobs: int
) -> None:
    shop, _, approval_id = await _waiting(engine)
    assert await _decide(shop, approval_id, decision) == status
    assert await shop.values("SELECT status FROM refunds") == [status]
    assert await shop.values("SELECT count(*) FROM outbox_jobs") == [jobs]
    assert await shop.values("SELECT decided_by FROM approvals") == ["staff-1"]


async def test_br_07_only_one_of_many_decisions_wins(engine: AsyncEngine) -> None:
    shop, _, approval_id = await _waiting(engine)
    decisions = [Decision.APPROVE, Decision.REJECT] * 3
    results = await asyncio.gather(*(_decide(shop, approval_id, d) for d in decisions))
    assert results.count(DecisionProblem.ALREADY_DECIDED) == 5
    (winner,) = [result for result in results if isinstance(result, RefundStatus)]
    assert await shop.values("SELECT status FROM refunds") == [winner]


async def test_br_07_a_rejected_piece_can_be_asked_for_again(engine: AsyncEngine) -> None:
    shop, order, approval_id = await _waiting(engine)
    assert await shop.refund(order) is Refusal.QUANTITY_NOT_AVAILABLE
    await _decide(shop, approval_id, Decision.REJECT)
    accepted(await shop.refund(order))


async def test_br_07_the_rules_are_checked_again(
    engine: AsyncEngine, owner_engine: AsyncEngine
) -> None:
    shop, order, approval_id = await _waiting(engine)
    async with owner_engine.begin() as connection:
        change = text("UPDATE orders SET status = 'shipped', delivered_at = NULL WHERE id = :id")
        await connection.execute(change, {"id": order.id})
    assert await _decide(shop, approval_id, Decision.APPROVE) is Refusal.ORDER_NOT_DELIVERED
    assert await shop.values("SELECT status FROM refunds") == ["awaiting_approval"]
    assert await _decide(shop, approval_id, Decision.REJECT) is RefundStatus.REJECTED


async def test_another_sandbox_s_approval_does_not_exist(engine: AsyncEngine) -> None:
    _, _, approval_id = await _waiting(engine)
    stranger = await open_shop(engine, sample_order())
    result = await _decide(stranger, approval_id, Decision.APPROVE)
    assert result is DecisionProblem.APPROVAL_NOT_FOUND
    assert await _decide(stranger, uuid4(), Decision.REJECT) is DecisionProblem.APPROVAL_NOT_FOUND
