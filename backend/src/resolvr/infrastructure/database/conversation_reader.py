"""A conversation with its messages, as the customer sees it."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.ports.conversation_reader import (
    PolicySource,
    ReadConversation,
    ReadMessage,
    ReadRefund,
)
from resolvr.domain.conversation import Author, ConversationStatus
from resolvr.domain.refund import RefundStatus
from resolvr.domain.shop import Language
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction

_READ_CONVERSATION = text("""
    SELECT conversations.id, customers.name, conversations.language, conversations.status,
           EXISTS (SELECT FROM agent_runs WHERE conversation_id = conversations.id
                   AND agent_runs.status IN ('queued', 'running')) AS is_agent_working
    FROM conversations JOIN customers ON customers.id = conversations.customer_id
    WHERE conversations.sandbox_id = :sandbox_id AND conversations.id = :id
""")

# The titles come in the conversation's language, in the order the agent named them.
_READ_MESSAGES = text("""
    SELECT messages.id, author, messages.body, messages.created_at,
           (SELECT coalesce(json_agg(json_build_array(passage.source, title, heading)
                                     ORDER BY named.position), '[]')
            FROM unnest(messages.sources) WITH ORDINALITY AS named (source, position)
            JOIN policy_passages AS passage
              ON passage.source = named.source AND passage.language = :language) AS sources
    FROM messages
    WHERE messages.sandbox_id = :sandbox_id AND conversation_id = :id
    ORDER BY sequence
    LIMIT 500
""")


_READ_REFUNDS = text("""
    SELECT refunds.id, orders.number, amount_minor, refunds.currency, refunds.status
    FROM refunds JOIN orders ON orders.id = refunds.order_id
    WHERE refunds.sandbox_id = :sandbox_id AND conversation_id = :id
    ORDER BY refunds.created_at
""")


class PostgresConversationReader:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def read(self, sandbox_id: UUID, conversation_id: UUID) -> ReadConversation | None:
        values = {"sandbox_id": sandbox_id, "id": conversation_id}
        async with sandbox_transaction(self._engine, sandbox_id) as connection:
            found = (await connection.execute(_READ_CONVERSATION, values)).one_or_none()
            if found is None:
                return None
            rows = await connection.execute(_READ_MESSAGES, values | {"language": found.language})
            messages = tuple(
                ReadMessage(
                    id=row.id,
                    author=Author(row.author),
                    body=row.body,
                    sent_at=row.created_at,
                    sources=tuple(PolicySource(*source) for source in row.sources),
                )
                for row in rows
            )
            refunds = tuple(
                ReadRefund(
                    row.id, row.number, row.amount_minor, row.currency, RefundStatus(row.status)
                )
                for row in await connection.execute(_READ_REFUNDS, values)
            )
        return ReadConversation(
            id=found.id,
            customer_name=found.name,
            language=Language(found.language),
            status=ConversationStatus(found.status),
            is_agent_working=found.is_agent_working,
            messages=messages,
            refunds=refunds,
        )
