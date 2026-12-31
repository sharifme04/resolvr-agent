"""One customer's support thread, and the agent's runs in it."""

from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Final
from uuid import UUID

from resolvr.domain.limits import (
    RUN_MAX_COST_USD,
    RUN_MAX_DISCARDED,
    RUN_MAX_MODEL_CALLS,
    RUN_MAX_TIME,
)
from resolvr.domain.shop import Language


class ConversationStatus(StrEnum):
    WITH_AGENT = "with_agent"
    WITH_STAFF = "with_staff"
    CLOSED = "closed"


class Author(StrEnum):
    CUSTOMER = "customer"
    AGENT = "agent"
    STAFF = "staff"
    SYSTEM = "system"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    HANDED_OVER = "handed_over"
    FAILED = "failed"


class HandoverReason(StrEnum):
    """Why a person has the conversation."""

    CUSTOMER_ASKED = "customer_asked"
    STAFF_TASK = "staff_task"
    UNCLEAR = "unclear"
    POLICY_UNKNOWN = "policy_unknown"
    COMPLAINT = "complaint"
    RUN_LIMIT = "run_limit"
    MODEL_UNAVAILABLE = "model_unavailable"
    MODEL_REFUSED = "model_refused"
    INTERNAL_ERROR = "internal_error"
    DAILY_LIMIT = "daily_limit"
    REFUND_FAILED = "refund_failed"
    STAFF_TOOK_OVER = "staff_took_over"


_NEXT_STATUSES: Final = {
    ConversationStatus.WITH_AGENT: {ConversationStatus.WITH_STAFF, ConversationStatus.CLOSED},
    ConversationStatus.WITH_STAFF: {ConversationStatus.WITH_AGENT, ConversationStatus.CLOSED},
    ConversationStatus.CLOSED: frozenset[ConversationStatus](),
}


def can_change_status(current: ConversationStatus, wanted: ConversationStatus) -> bool:
    return wanted in _NEXT_STATUSES[current]


@dataclass(frozen=True, slots=True)
class Conversation:
    id: UUID
    customer_id: UUID
    customer_name: str
    language: Language
    status: ConversationStatus
    read_up_to: int
    """The sequence number of the last message that the agent has in its transcript."""


@dataclass(frozen=True, slots=True)
class Message:
    id: UUID
    sequence: int
    author: Author
    body: str


@dataclass(frozen=True, slots=True)
class RunUse:
    """What a run has used so far, also before a crash."""

    model_calls: int
    discarded: int
    cost_usd: Decimal
    elapsed: timedelta

    @property
    def remaining_time(self) -> timedelta:
        return RUN_MAX_TIME - self.elapsed

    @property
    def is_exhausted(self) -> bool:
        """BR-13."""
        return (
            self.model_calls >= RUN_MAX_MODEL_CALLS
            or self.discarded > RUN_MAX_DISCARDED
            or self.cost_usd >= RUN_MAX_COST_USD
            or self.remaining_time <= timedelta(0)
        )


@dataclass(frozen=True, slots=True)
class Reply:
    """What the agent says, and the policy passages it relies on (BR-10)."""

    body: str
    sources: tuple[str, ...] = field(default=())
