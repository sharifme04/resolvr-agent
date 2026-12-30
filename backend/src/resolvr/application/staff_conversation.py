"""What staff do in a conversation: answer, take over, give back, close."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final
from uuid import UUID, uuid4

from resolvr.application.fixed_messages import FixedMessage, fixed_text
from resolvr.application.hand_over import Handover, hand_over
from resolvr.application.ports.unit_of_work import Actor, OpenUnitOfWork, UnitOfWork
from resolvr.application.send_message import queue_run
from resolvr.domain.conversation import (
    Author,
    Conversation,
    ConversationStatus,
    HandoverReason,
    Reply,
    can_change_status,
)


class StaffProblem(StrEnum):
    CONVERSATION_NOT_FOUND = "CONVERSATION_NOT_FOUND"
    CONVERSATION_NOT_WITH_STAFF = "CONVERSATION_NOT_WITH_STAFF"
    STATUS_CHANGE_NOT_POSSIBLE = "STATUS_CHANGE_NOT_POSSIBLE"


@dataclass(frozen=True, slots=True)
class StaffMessage:
    id: UUID
    """Chosen by the client, so sending again after a lost answer adds nothing."""
    body: str
    actor: Actor


_TOOK_OVER: Final = Handover(HandoverReason.STAFF_TOOK_OVER, "")


async def send_staff_message(
    open_work: OpenUnitOfWork, sandbox_id: UUID, conversation_id: UUID, message: StaffMessage
) -> StaffProblem | None:
    async with open_work(sandbox_id) as work:
        conversation = await work.conversations.lock(conversation_id)
        if conversation is None:
            return StaffProblem.CONVERSATION_NOT_FOUND
        if await work.conversations.has_message(message.id):
            return None
        # Otherwise the agent and a person would answer side by side.
        if conversation.status is not ConversationStatus.WITH_STAFF:
            return StaffProblem.CONVERSATION_NOT_WITH_STAFF
        await work.conversations.add_message(
            message.id, conversation.id, Author.STAFF, Reply(message.body)
        )
        await work.record(message.actor, "staff_replied", conversation.id)
        return None


async def change_conversation_status(
    open_work: OpenUnitOfWork,
    address: tuple[UUID, UUID],
    status: ConversationStatus,
    actor: Actor,
) -> StaffProblem | None:
    """`address` is the sandbox and the conversation."""
    sandbox_id, conversation_id = address
    async with open_work(sandbox_id) as work:
        conversation = await work.conversations.lock(conversation_id)
        if conversation is None:
            return StaffProblem.CONVERSATION_NOT_FOUND
        if not can_change_status(conversation.status, status):
            return StaffProblem.STATUS_CHANGE_NOT_POSSIBLE
        if status is ConversationStatus.WITH_STAFF:
            await hand_over(work, conversation, _TOOK_OVER, actor)
        elif status is ConversationStatus.CLOSED:
            await _announce(work, conversation, status, FixedMessage.CLOSED)
            await work.record(actor, "conversation_closed", conversation.id)
        else:
            await _give_back(work, conversation, actor)
        return None


async def _give_back(work: UnitOfWork, conversation: Conversation, actor: Actor) -> None:
    unread = await work.conversations.unread_by_agent(conversation)
    await _announce(work, conversation, ConversationStatus.WITH_AGENT, FixedMessage.AGENT_CONTINUES)
    await work.record(actor, "conversation_given_back", conversation.id)
    people = [message.author for message in unread if message.author is not Author.SYSTEM]
    # The agent speaks only if the customer still waits for an answer.
    if people and people[-1] is Author.CUSTOMER:
        await queue_run(work, conversation.id)


async def _announce(
    work: UnitOfWork, conversation: Conversation, status: ConversationStatus, message: FixedMessage
) -> None:
    await work.conversations.change_status(conversation.id, status)
    words = fixed_text(message, conversation.language)
    await work.conversations.add_message(uuid4(), conversation.id, Author.SYSTEM, Reply(words))
