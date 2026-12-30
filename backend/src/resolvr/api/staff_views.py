"""The staff's views as JSON."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from resolvr.application.ports.conversations import StepKind
from resolvr.domain.conversation import ConversationStatus, HandoverReason, RunStatus


class _View(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class InboxEntryView(_View):
    id: UUID
    customer_name: str
    status: ConversationStatus
    handover_reason: HandoverReason | None
    handover_summary: str
    last_message: str
    last_message_at: datetime


class InboxView(BaseModel):
    items: list[InboxEntryView]


class StepView(_View):
    kind: StepKind
    tool_name: str | None
    outcome: str
    duration_ms: int
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    # A number for showing only; sums are made in the database, on exact decimals.
    cost_usd: float


class RunView(_View):
    id: UUID
    status: RunStatus
    outcome: str | None
    model: str | None
    started_at: datetime | None
    finished_at: datetime | None
    steps: list[StepView]


class RunList(BaseModel):
    items: list[RunView]


class MetricsView(_View):
    conversations: int
    resolved_by_agent: int
    handed_over: int
    cost_usd: float
    median_run_seconds: float | None
