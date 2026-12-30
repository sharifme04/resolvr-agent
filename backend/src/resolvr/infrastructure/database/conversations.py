"""Conversations and their messages inside one transaction."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from resolvr.domain.conversation import Author, Conversation, ConversationStatus, Message, Reply
from resolvr.domain.limits import SANDBOX_MAX_MESSAGES
from resolvr.domain.shop import Language

_CREATE = text("""
    INSERT INTO conversations (id, sandbox_id, customer_id, language)
    SELECT :id, sandbox_id, id, language FROM customers WHERE id = :customer_id
""")

_LOCK = text("""
    SELECT conversations.id, customer_id, name, conversations.language, status, read_up_to
    FROM conversations JOIN customers ON customers.id = customer_id
    WHERE conversations.id = :id
    FOR UPDATE OF conversations
""")

_STATUS = text("SELECT status FROM conversations WHERE id = :id")

_COUNT_MESSAGE = text("""
    UPDATE sandboxes SET messages_used = messages_used + 1
    WHERE id = current_sandbox_id() AND messages_used < :maximum
""")

_HAS_MESSAGE = text("SELECT EXISTS (SELECT FROM messages WHERE id = :id)")

_ADD_MESSAGE = text("""
    INSERT INTO messages (id, sandbox_id, conversation_id, author, body, sources)
    VALUES (:id, current_sandbox_id(), :conversation_id, :author, :body, :sources)
""")

_UNREAD = text("""
    SELECT id, sequence, author, body FROM messages
    WHERE conversation_id = :id AND sequence > :read_up_to AND author <> 'agent'
    ORDER BY sequence
""")

_MARK_READ = text("UPDATE conversations SET read_up_to = :sequence WHERE id = :id")
_CHANGE_STATUS = text("UPDATE conversations SET status = :status WHERE id = :id")
_NOTE_HANDOVER = text("""
    UPDATE conversations SET handover_reason = :reason, handover_summary = :summary WHERE id = :id
""")


class PostgresConversations:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection
        self.locked: set[UUID] = set()
        """What this transaction may have changed."""

    async def create(self, conversation_id: UUID, customer_id: UUID) -> bool:
        values = {"id": conversation_id, "customer_id": customer_id}
        return (await self._connection.execute(_CREATE, values)).rowcount == 1

    async def lock(self, conversation_id: UUID) -> Conversation | None:
        row = (await self._connection.execute(_LOCK, {"id": conversation_id})).one_or_none()
        if row is None:
            return None
        self.locked.add(conversation_id)
        return Conversation(
            id=row.id,
            customer_id=row.customer_id,
            customer_name=row.name,
            language=Language(row.language),
            status=ConversationStatus(row.status),
            read_up_to=row.read_up_to,
        )

    async def status(self, conversation_id: UUID) -> ConversationStatus | None:
        status = await self._connection.scalar(_STATUS, {"id": conversation_id})
        return ConversationStatus(status) if status else None

    async def count_customer_message(self) -> bool:
        values = {"maximum": SANDBOX_MAX_MESSAGES}
        return (await self._connection.execute(_COUNT_MESSAGE, values)).rowcount == 1

    async def has_message(self, message_id: UUID) -> bool:
        return (await self._connection.execute(_HAS_MESSAGE, {"id": message_id})).scalar_one()

    async def add_message(
        self, message_id: UUID, conversation_id: UUID, author: Author, reply: Reply
    ) -> None:
        values = {
            "id": message_id,
            "conversation_id": conversation_id,
            "author": author.value,
            "body": reply.body,
            "sources": list(reply.sources),
        }
        await self._connection.execute(_ADD_MESSAGE, values)

    async def unread_by_agent(self, conversation: Conversation) -> list[Message]:
        values = {"id": conversation.id, "read_up_to": conversation.read_up_to}
        rows = await self._connection.execute(_UNREAD, values)
        return [Message(row.id, row.sequence, Author(row.author), row.body) for row in rows]

    async def mark_read(self, conversation_id: UUID, sequence: int) -> None:
        await self._connection.execute(_MARK_READ, {"id": conversation_id, "sequence": sequence})

    async def change_status(self, conversation_id: UUID, status: ConversationStatus) -> None:
        values = {"id": conversation_id, "status": status.value}
        await self._connection.execute(_CHANGE_STATUS, values)

    async def note_handover(self, conversation_id: UUID, reason: str, summary: str) -> None:
        values = {"id": conversation_id, "reason": reason, "summary": summary}
        await self._connection.execute(_NOTE_HANDOVER, values)
