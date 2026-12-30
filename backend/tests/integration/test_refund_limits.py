"""BR-02 to BR-06 on a real database, with requests that arrive together."""

import asyncio

from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.domain.refund import Refund, RefundStatus, Refusal
from resolvr.domain.shop import OrderStatus
from tests.support.shop import accepted, open_shop, sample_order


async def test_br_04_a_small_refund_is_approved_and_queued_at_once(engine: AsyncEngine) -> None:
    order = sample_order(paid_minor=200_000)
    shop = await open_shop(engine, order)
    refund = accepted(await shop.refund(order))
    assert (refund.status, refund.amount_minor) == (RefundStatus.APPROVED, 200_000)
    assert await shop.values("SELECT payload->>'refund_id' FROM outbox_jobs") == [str(refund.id)]
    assert await shop.values("SELECT id FROM approvals") == []


async def test_br_04_a_large_refund_waits_and_nothing_is_queued(engine: AsyncEngine) -> None:
    order = sample_order(paid_minor=200_001)
    shop = await open_shop(engine, order)
    refund = accepted(await shop.refund(order))
    assert refund.status is RefundStatus.AWAITING_APPROVAL
    assert await shop.values("SELECT cause FROM approvals") == ["above_auto_limit"]
    assert await shop.values("SELECT id FROM outbox_jobs") == []


async def test_br_03_parallel_requests_refund_one_piece_once(engine: AsyncEngine) -> None:
    order = sample_order()
    shop = await open_shop(engine, order)
    results = await asyncio.gather(*(shop.refund(order) for _ in range(8)))
    assert sum(isinstance(result, Refund) for result in results) == 1
    assert results.count(Refusal.QUANTITY_NOT_AVAILABLE) == 7


async def test_br_03_the_same_request_again_returns_the_same_refund(engine: AsyncEngine) -> None:
    order = sample_order(quantity=3)
    shop = await open_shop(engine, order)
    results = await asyncio.gather(*(shop.refund(order, key="call-1") for _ in range(5)))
    assert len({accepted(result).id for result in results}) == 1
    assert await shop.values("SELECT count(*) FROM refunds") == [1]


async def test_br_04_parallel_small_refunds_cannot_pass_the_30_day_limit(
    engine: AsyncEngine,
) -> None:
    orders = [sample_order(paid_minor=200_000) for _ in range(4)]
    shop = await open_shop(engine, *orders)
    results = await asyncio.gather(*(shop.refund(order) for order in orders))
    statuses = sorted(accepted(result).status for result in results)
    assert statuses == ["approved", "approved", "awaiting_approval", "awaiting_approval"]
    assert set(await shop.values("SELECT cause FROM approvals")) == {"above_30_day_limit"}


async def test_br_01_another_customer_s_order_does_not_exist(engine: AsyncEngine) -> None:
    order = sample_order()
    owner, stranger = await open_shop(engine, order), await open_shop(engine, sample_order())
    assert await stranger.refund(order) is Refusal.ORDER_NOT_FOUND
    assert await stranger.cancel(order) is Refusal.ORDER_NOT_FOUND
    assert await owner.values("SELECT id FROM refunds") == []


async def test_br_06_cancelling_refunds_everything_once(engine: AsyncEngine) -> None:
    order = sample_order(paid_minor=50_000, quantity=2, status=OrderStatus.PLACED)
    shop = await open_shop(engine, order)
    results = await asyncio.gather(*(shop.cancel(order) for _ in range(4)))
    refunds = [result for result in results if isinstance(result, Refund)]
    assert [refund.amount_minor for refund in refunds] == [50_000]
    assert results.count(Refusal.ORDER_ALREADY_CANCELLED) == 3
    assert await shop.values("SELECT status FROM orders") == ["cancelled"]


async def test_br_14_every_change_is_in_the_audit_trail(engine: AsyncEngine) -> None:
    order = sample_order(paid_minor=50_000, status=OrderStatus.PLACED)
    shop = await open_shop(engine, order)
    await shop.cancel(order)
    events = await shop.values("SELECT actor_kind || ':' || action FROM audit_events")
    assert sorted(map(str, events)) == ["agent:order_cancelled", "agent:refund_approved"]
