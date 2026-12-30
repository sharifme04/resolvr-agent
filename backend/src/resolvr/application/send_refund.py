"""Sending an approved refund to the payment provider."""

from typing import Final
from uuid import UUID

from resolvr.application.ports.payment_provider import PaymentProvider, PaymentResult
from resolvr.application.ports.unit_of_work import Actor, ActorKind, OpenUnitOfWork
from resolvr.application.refund_news import tell_customer
from resolvr.domain.refund import Refund, RefundStatus

PAYMENT_WORKER: Final = Actor(ActorKind.SYSTEM, "payment_worker")


async def send_refund(
    open_work: OpenUnitOfWork, provider: PaymentProvider, sandbox_id: UUID, refund_id: UUID
) -> bool:
    """Tells whether the refund is settled. If not, call again with the same ids."""
    refund = await _start_sending(open_work, sandbox_id, refund_id)
    if refund is None:
        return True
    # The refund's id is the key, so every retry names the same payment (BR-08).
    result = await provider.send_refund(str(refund.id), refund.amount_minor, refund.currency)
    if result is PaymentResult.UNKNOWN:
        return False
    status = RefundStatus.PAID if result is PaymentResult.PAID else RefundStatus.FAILED
    async with open_work(sandbox_id) as work:
        if await work.refunds.change_status(refund_id, RefundStatus.SENDING, status):
            await work.record(PAYMENT_WORKER, f"refund_{status}", refund_id)
            await tell_customer(work, refund, status, PAYMENT_WORKER)
    return True


async def _start_sending(
    open_work: OpenUnitOfWork, sandbox_id: UUID, refund_id: UUID
) -> Refund | None:
    """The refund to send, or `None` when there is nothing left to send."""
    async with open_work(sandbox_id) as work:
        await work.refunds.change_status(refund_id, RefundStatus.APPROVED, RefundStatus.SENDING)
        refund = await work.refunds.find(refund_id)
    return refund if refund and refund.status is RefundStatus.SENDING else None
