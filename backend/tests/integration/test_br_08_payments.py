"""BR-08: the same refund sent to the payment provider again never pays twice."""

import asyncio
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.ports.payment_provider import PaymentResult
from resolvr.application.send_refund import send_refund
from resolvr.infrastructure.database.unit_of_work import unit_of_work_opener
from resolvr.infrastructure.payments.fake_provider import FakePaymentProvider
from tests.support.shop import TestShop, accepted, open_shop, sample_order


class TimingOutProvider(FakePaymentProvider):
    """Moves the money, but its first answers get lost on the way back."""

    def __init__(self, engine: AsyncEngine, lost_answers: int) -> None:
        super().__init__(engine)
        self._lost_answers = lost_answers

    async def send_refund(
        self, idempotency_key: str, amount_minor: int, currency: str
    ) -> PaymentResult:
        result = await super().send_refund(idempotency_key, amount_minor, currency)
        if self._lost_answers == 0:
            return result
        self._lost_answers -= 1
        return PaymentResult.UNKNOWN


class RefusingProvider:
    async def send_refund(
        self, idempotency_key: str, amount_minor: int, currency: str
    ) -> PaymentResult:
        del idempotency_key, amount_minor, currency
        return PaymentResult.REFUSED


async def _approved_refund(engine: AsyncEngine) -> tuple[TestShop, UUID]:
    order = sample_order()
    shop = await open_shop(engine, order)
    return shop, accepted(await shop.refund(order)).id


async def _payments(engine: AsyncEngine, refund_id: UUID) -> int:
    query = text("SELECT count(*) FROM fake_provider_payments WHERE idempotency_key = :key")
    async with engine.connect() as connection:
        return (await connection.execute(query, {"key": str(refund_id)})).scalar_one()


async def test_br_08_a_lost_answer_is_retried_and_pays_once(engine: AsyncEngine) -> None:
    shop, refund_id = await _approved_refund(engine)
    provider = TimingOutProvider(engine, lost_answers=2)
    opener = unit_of_work_opener(engine)
    for expected_done, expected_status in ((False, "sending"), (False, "sending"), (True, "paid")):
        done = await send_refund(opener, provider, shop.sandbox_id, refund_id)
        assert done is expected_done
        assert await shop.values("SELECT status FROM refunds") == [expected_status]
    assert await _payments(engine, refund_id) == 1


async def test_br_08_two_workers_at_once_pay_once(engine: AsyncEngine) -> None:
    shop, refund_id = await _approved_refund(engine)
    opener, provider = unit_of_work_opener(engine), FakePaymentProvider(engine)
    await asyncio.gather(
        *(send_refund(opener, provider, shop.sandbox_id, refund_id) for _ in range(5))
    )
    assert await _payments(engine, refund_id) == 1
    paid_events = "SELECT count(*) FROM audit_events WHERE action = 'refund_paid'"
    assert await shop.values(paid_events) == [1]


async def test_a_refused_payment_fails_and_frees_the_order_line(engine: AsyncEngine) -> None:
    order = sample_order()
    shop = await open_shop(engine, order)
    refund = accepted(await shop.refund(order))
    opener = unit_of_work_opener(engine)
    assert await send_refund(opener, RefusingProvider(), shop.sandbox_id, refund.id)
    assert await shop.values("SELECT status FROM refunds") == ["failed"]
    accepted(await shop.refund(order))


async def test_a_refund_that_waits_for_approval_is_never_sent(engine: AsyncEngine) -> None:
    order = sample_order(paid_minor=900_000)
    shop = await open_shop(engine, order)
    refund = accepted(await shop.refund(order))
    opener, provider = unit_of_work_opener(engine), FakePaymentProvider(engine)
    assert await send_refund(opener, provider, shop.sandbox_id, refund.id)
    assert await _payments(engine, refund.id) == 0
    assert await shop.values("SELECT status FROM refunds") == ["awaiting_approval"]
