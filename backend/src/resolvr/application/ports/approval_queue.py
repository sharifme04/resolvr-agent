"""What staff see before they decide."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from resolvr.domain.refund import ApprovalCause


@dataclass(frozen=True, slots=True)
class QueuedLine:
    title: str
    quantity: int
    amount_minor: int


@dataclass(frozen=True, slots=True)
class QueuedApproval:
    id: UUID
    refund_id: UUID
    order_number: str
    customer_name: str
    amount_minor: int
    currency: str
    reason: str
    cause: ApprovalCause
    requested_at: datetime
    lines: tuple[QueuedLine, ...]


class ApprovalQueue(Protocol):
    async def list_open(self, sandbox_id: UUID) -> list[QueuedApproval]: ...
