"""Passing a conversation from the agent to a person."""

from dataclasses import dataclass
from uuid import uuid4

from resolvr.application.fixed_messages import FixedMessage, fixed_text
from resolvr.application.ports.unit_of_work import Actor, UnitOfWork
from resolvr.domain.conversation import (
    Author,
    Conversation,
    ConversationStatus,
    HandoverReason,
    Reply,
)


@dataclass(frozen=True, slots=True)
class Handover:
    reason: HandoverReason
    summary: str


async def hand_over(
    work: UnitOfWork, conversation: Conversation, handover: Handover, actor: Actor
) -> None:
    """The conversation must be locked by the caller."""
    if conversation.status is not ConversationStatus.WITH_AGENT:
        return
    await work.conversations.change_status(conversation.id, ConversationStatus.WITH_STAFF)
    await work.conversations.note_handover(conversation.id, handover.reason, handover.summary)
    is_daily_limit = handover.reason is HandoverReason.DAILY_LIMIT
    message = FixedMessage.DAILY_LIMIT if is_daily_limit else FixedMessage.HANDED_OVER
    words = fixed_text(message, conversation.language)
    await work.conversations.add_message(uuid4(), conversation.id, Author.SYSTEM, Reply(words))
    await work.record(actor, "conversation_handed_over", conversation.id)
