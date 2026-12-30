"""Saves a priced refund: paid at once inside the limits, otherwise for approval."""

from dataclasses import dataclass
from typing import Final
from uuid import UUID, uuid4

from resolvr.application.ports.unit_of_work import Actor, UnitOfWork
from resolvr.domain.limits import AUTO_REFUND_PERIOD
from resolvr.domain.refund import Refund, RefundLine, RefundStatus
from resolvr.domain.refund_rules import approval_cause
from resolvr.domain.shop import Order

SEND_REFUND_JOB: Final = "send_refund"


@dataclass(frozen=True, slots=True)
class RefundOrigin:
    """Who asked for it, why, and the key that makes asking again harmless."""

    actor: Actor
    reason: str
    idempotency_key: str
    conversation_id: UUID | None = None


async def record_refund(
    work: UnitOfWork, order: Order, lines: tuple[RefundLine, ...], origin: RefundOrigin
) -> Refund:
    """The customer must be locked already, or the 30-day total could be outdated."""
    now = await work.current_time()
    amount = sum(line.amount_minor for line in lines)
    earlier = await work.refunds.automatic_total_since(order.customer_id, now - AUTO_REFUND_PERIOD)
    cause = approval_cause(amount, earlier)
    refund = Refund(
        id=uuid4(),
        customer_id=order.customer_id,
        order_id=order.id,
        amount_minor=amount,
        currency=order.currency,
        reason=origin.reason,
        status=RefundStatus.AWAITING_APPROVAL if cause else RefundStatus.APPROVED,
        is_automatic=cause is None,
        created_at=now,
        conversation_id=origin.conversation_id,
    )
    await work.refunds.add(refund, lines, origin.idempotency_key)
    await work.record(origin.actor, f"refund_{refund.status}", refund.id)
    if cause:
        await work.approvals.add(refund.id, cause)
    else:
        await queue_refund_payment(work, refund.id)
    return refund


async def queue_refund_payment(work: UnitOfWork, refund_id: UUID) -> None:
    await work.queue_job(SEND_REFUND_JOB, {"refund_id": str(refund_id)})
