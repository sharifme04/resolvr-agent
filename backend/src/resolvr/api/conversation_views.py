"""A conversation as JSON."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints

from resolvr.domain.conversation import Author, ConversationStatus
from resolvr.domain.limits import MESSAGE_MAX_CHARS
from resolvr.domain.refund import RefundStatus
from resolvr.domain.shop import Language


class NewMessage(BaseModel):
    id: UUID
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MESSAGE_MAX_CHARS)
    ]


class SourceView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: str
    title: str
    heading: str


class MessageView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    author: Author
    body: str
    sent_at: datetime
    sources: list[SourceView]


class RefundView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_number: str
    amount_minor: int
    currency: str
    status: RefundStatus


class ConversationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_name: str
    language: Language
    status: ConversationStatus
    is_agent_working: bool
    messages: list[MessageView]
    refunds: list[RefundView]
