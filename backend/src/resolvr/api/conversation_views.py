"""A conversation as JSON."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from resolvr.domain.conversation import Author, ConversationStatus
from resolvr.domain.shop import Language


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


class ConversationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_name: str
    language: Language
    status: ConversationStatus
    is_agent_working: bool
    messages: list[MessageView]
