"""Telling the customer how a refund ended, in the conversation where they asked."""

from typing import Final
from uuid import uuid4

from resolvr.application.fixed_messages import FixedMessage, fixed_text
from resolvr.application.hand_over import Handover, hand_over
from resolvr.application.ports.unit_of_work import Actor, UnitOfWork
from resolvr.domain.conversation import Author, HandoverReason, Reply
from resolvr.domain.money import money_text
from resolvr.domain.refund import Refund, RefundStatus

_NEWS: Final = {
    RefundStatus.PAID: FixedMessage.REFUND_PAID,
    RefundStatus.REJECTED: FixedMessage.REFUND_REJECTED,
    RefundStatus.FAILED: FixedMessage.REFUND_FAILED,
}


async def tell_customer(
    work: UnitOfWork, refund: Refund, status: RefundStatus, actor: Actor
) -> None:
    if refund.conversation_id is None or status not in _NEWS:
        return
    conversation = await work.conversations.lock(refund.conversation_id)
    if conversation is None:
        return
    words = fixed_text(
        _NEWS[status],
        conversation.language,
        amount=money_text(refund.amount_minor, refund.currency, conversation.language),
        order=await work.orders.number(refund.order_id),
    )
    await work.conversations.add_message(uuid4(), conversation.id, Author.SYSTEM, Reply(words))
    if status is RefundStatus.FAILED:
        summary = f"The payment provider refused refund {refund.id}."
        await hand_over(work, conversation, Handover(HandoverReason.REFUND_FAILED, summary), actor)
