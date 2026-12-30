"""What a customer sees of a conversation."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from resolvr.domain.conversation import Author, ConversationStatus
from resolvr.domain.refund import RefundStatus
from resolvr.domain.shop import Language


@dataclass(frozen=True, slots=True)
class PolicySource:
    source: str
    title: str
    heading: str


@dataclass(frozen=True, slots=True)
class ReadMessage:
    id: UUID
    author: Author
    body: str
    sent_at: datetime
    sources: tuple[PolicySource, ...]


@dataclass(frozen=True, slots=True)
class ReadRefund:
    id: UUID
    order_number: str
    amount_minor: int
    currency: str
    status: RefundStatus


@dataclass(frozen=True, slots=True)
class ReadConversation:
    id: UUID
    customer_name: str
    language: Language
    status: ConversationStatus
    is_agent_working: bool
    messages: tuple[ReadMessage, ...]
    refunds: tuple[ReadRefund, ...]


class ConversationReader(Protocol):
    async def read(self, sandbox_id: UUID, conversation_id: UUID) -> ReadConversation | None: ...
