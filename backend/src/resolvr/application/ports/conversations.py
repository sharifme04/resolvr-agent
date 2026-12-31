"""Conversations, runs and transcripts inside one transaction."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from resolvr.domain.conversation import (
    Author,
    Conversation,
    ConversationStatus,
    Message,
    Reply,
    RunStatus,
    RunUse,
)

# Any: the content is the model provider's own JSON, kept exactly as it came.
type Block = dict[str, Any]


@dataclass(frozen=True, slots=True)
class TranscriptEntry:
    role: str
    content: str | list[Block]


@dataclass(frozen=True, slots=True)
class Run:
    id: UUID
    conversation_id: UUID
    status: RunStatus


class StepKind(StrEnum):
    MODEL = "model"
    TOOL = "tool"


@dataclass(frozen=True, slots=True)
class Step:
    kind: StepKind
    outcome: str
    duration_ms: int
    tool_name: str | None = None
    input_tokens: int = 0
    cached_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Decimal = Decimal(0)


class Conversations(Protocol):
    async def create(self, conversation_id: UUID, customer_id: UUID) -> bool:
        """Tells whether the customer exists."""
        ...

    async def lock(self, conversation_id: UUID) -> Conversation | None:
        """Makes everyone who changes this conversation wait for each other."""
        ...

    async def status(self, conversation_id: UUID) -> ConversationStatus | None: ...

    async def count_customer_message(self) -> bool:
        """Uses up one message of the sandbox; tells whether one was left."""
        ...

    async def has_message(self, message_id: UUID) -> bool: ...

    async def add_message(
        self, message_id: UUID, conversation_id: UUID, author: Author, reply: Reply
    ) -> None: ...

    async def unread_by_agent(self, conversation: Conversation) -> list[Message]: ...

    async def mark_read(self, conversation_id: UUID, sequence: int) -> None: ...

    async def change_status(self, conversation_id: UUID, status: ConversationStatus) -> None: ...

    async def note_handover(self, conversation_id: UUID, reason: str, summary: str) -> None: ...


class Runs(Protocol):
    async def queue(self, conversation_id: UUID) -> UUID | None:
        """The new run, or `None` if the conversation already has an unfinished one."""
        ...

    async def find(self, run_id: UUID) -> Run | None: ...

    async def start(self, run_id: UUID, model: str, prompt_version: str) -> None: ...

    async def finish(self, run_id: UUID, status: RunStatus, outcome: str) -> None: ...

    async def add_step(self, run_id: UUID, step: Step) -> None: ...

    async def use(self, run_id: UUID) -> RunUse: ...

    async def spent_today_usd(self) -> Decimal:
        """What all sandboxes together have spent today (BR-16)."""
        ...


class Transcripts(Protocol):
    async def read(self, conversation_id: UUID) -> list[TranscriptEntry]: ...

    async def append(self, conversation_id: UUID, entries: list[TranscriptEntry]) -> None: ...
