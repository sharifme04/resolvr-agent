"""What staff see: the inbox, the agent's runs and the numbers."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from resolvr.application.ports.conversations import StepKind
from resolvr.domain.conversation import ConversationStatus, HandoverReason, RunStatus


@dataclass(frozen=True, slots=True)
class InboxEntry:
    id: UUID
    customer_name: str
    status: ConversationStatus
    handover_reason: HandoverReason | None
    handover_summary: str
    last_message: str
    last_message_at: datetime


@dataclass(frozen=True, slots=True)
class ReadStep:
    kind: StepKind
    tool_name: str | None
    outcome: str
    duration_ms: int
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    cost_usd: Decimal


@dataclass(frozen=True, slots=True)
class ReadRun:
    id: UUID
    status: RunStatus
    outcome: str | None
    model: str | None
    started_at: datetime | None
    finished_at: datetime | None
    steps: tuple[ReadStep, ...]


@dataclass(frozen=True, slots=True)
class Metrics:
    conversations: int
    """Those with at least one message of the customer."""
    resolved_by_agent: int
    """Answered by the agent, with no handover and no refund that staff had to decide."""
    handed_over: int
    cost_usd: Decimal
    median_run_seconds: float | None


class StaffReader(Protocol):
    async def inbox(self, sandbox_id: UUID) -> list[InboxEntry]: ...

    async def runs(self, sandbox_id: UUID, conversation_id: UUID) -> list[ReadRun]: ...

    async def metrics(self, sandbox_id: UUID) -> Metrics: ...
