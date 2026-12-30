"""A customer writes; the agent answers in the background."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Final
from uuid import UUID

from resolvr.application.ports.unit_of_work import OpenUnitOfWork, UnitOfWork
from resolvr.domain.conversation import Author, ConversationStatus, Reply

RUN_AGENT_JOB: Final = "run_agent"


class MessageProblem(StrEnum):
    CONVERSATION_NOT_FOUND = "CONVERSATION_NOT_FOUND"
    CONVERSATION_CLOSED = "CONVERSATION_CLOSED"
    MESSAGE_LIMIT_REACHED = "MESSAGE_LIMIT_REACHED"


@dataclass(frozen=True, slots=True)
class CustomerMessage:
    id: UUID
    """Chosen by the client, so sending again after a lost answer adds nothing."""
    body: str


async def send_customer_message(
    open_work: OpenUnitOfWork, sandbox_id: UUID, conversation_id: UUID, message: CustomerMessage
) -> MessageProblem | None:
    """`None` when the message was accepted."""
    async with open_work(sandbox_id) as work:
        conversation = await work.conversations.lock(conversation_id)
        if conversation is None:
            return MessageProblem.CONVERSATION_NOT_FOUND
        if await work.conversations.has_message(message.id):
            return None
        if conversation.status is ConversationStatus.CLOSED:
            return MessageProblem.CONVERSATION_CLOSED
        if not await work.conversations.count_customer_message():
            return MessageProblem.MESSAGE_LIMIT_REACHED
        await work.conversations.add_message(
            message.id, conversation.id, Author.CUSTOMER, Reply(message.body)
        )
        # BR-12: while a person has the conversation, the agent stays silent.
        if conversation.status is ConversationStatus.WITH_AGENT:
            await queue_run(work, conversation.id)
        return None


async def queue_run(work: UnitOfWork, conversation_id: UUID) -> None:
    """If a run is already going, that run queues the next one when it ends."""
    run_id = await work.runs.queue(conversation_id)
    if run_id is not None:
        await work.queue_job(RUN_AGENT_JOB, {"run_id": str(run_id)})
