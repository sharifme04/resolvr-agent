"""Starting a conversation as one of the sandbox's customers."""

from uuid import UUID, uuid4

from resolvr.application.ports.unit_of_work import OpenUnitOfWork
from resolvr.domain.conversation import Conversation


async def start_conversation(
    open_work: OpenUnitOfWork, sandbox_id: UUID, customer_id: UUID
) -> Conversation | None:
    """`None` when the sandbox has no such customer."""
    conversation_id = uuid4()
    async with open_work(sandbox_id) as work:
        if not await work.conversations.create(conversation_id, customer_id):
            return None
        return await work.conversations.lock(conversation_id)
