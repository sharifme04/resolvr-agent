"""A staff member's yes or no to a refund (BR-07)."""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from resolvr.application.ports.unit_of_work import (
    Actor,
    OpenUnitOfWork,
    PendingApproval,
    UnitOfWork,
)
from resolvr.application.record_refund import queue_refund_payment
from resolvr.application.refund_news import tell_customer
from resolvr.domain.refund import Refund, RefundStatus, Refusal
from resolvr.domain.refund_rules import order_refusal


class Decision(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"


class DecisionProblem(StrEnum):
    APPROVAL_NOT_FOUND = "APPROVAL_NOT_FOUND"
    ALREADY_DECIDED = "ALREADY_DECIDED"


@dataclass(frozen=True, slots=True)
class StaffDecision:
    decision: Decision
    actor: Actor
    note: str


async def decide_approval(
    open_work: OpenUnitOfWork, sandbox_id: UUID, approval_id: UUID, answer: StaffDecision
) -> RefundStatus | DecisionProblem | Refusal:
    async with open_work(sandbox_id) as work:
        approval = await work.approvals.find(approval_id)
        if approval is None:
            return DecisionProblem.APPROVAL_NOT_FOUND
        if approval.is_decided:
            return DecisionProblem.ALREADY_DECIDED
        if answer.decision is Decision.APPROVE and (refusal := await _recheck(work, approval)):
            return refusal
        # Of two people deciding at once, only one changes the row.
        if not await work.approvals.decide(
            approval_id, answer.decision, answer.actor.id, answer.note
        ):
            return DecisionProblem.ALREADY_DECIDED
        return await _apply(work, approval.refund, answer)


async def _recheck(work: UnitOfWork, approval: PendingApproval) -> Refusal | None:
    refund = approval.refund
    await work.orders.lock_customer(refund.customer_id)
    order = await work.orders.lock_order(refund.customer_id, approval.order_number)
    if order is None:
        return Refusal.ORDER_NOT_FOUND
    # The window counts from when the customer asked: a slow answer is not their fault.
    return order_refusal(order, refund.created_at)


async def _apply(work: UnitOfWork, refund: Refund, answer: StaffDecision) -> RefundStatus:
    is_approved = answer.decision is Decision.APPROVE
    status = RefundStatus.APPROVED if is_approved else RefundStatus.REJECTED
    await work.refunds.change_status(refund.id, RefundStatus.AWAITING_APPROVAL, status)
    await work.record(answer.actor, f"refund_{status}", refund.id)
    if is_approved:
        await queue_refund_payment(work, refund.id)
    await tell_customer(work, refund, status, answer.actor)
    return status
