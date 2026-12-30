"""One database transaction inside one sandbox, as the use cases see it."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from resolvr.application.ports.conversations import Conversations, Runs, Transcripts
from resolvr.domain.refund import ApprovalCause, Refund, RefundLine, RefundStatus
from resolvr.domain.refund_rules import RefundedSoFar
from resolvr.domain.shop import Order, OrderStatus


class ActorKind(StrEnum):
    AGENT = "agent"
    STAFF = "staff"
    SYSTEM = "system"


@dataclass(frozen=True, slots=True)
class Actor:
    """Who does something, for the audit trail (BR-14)."""

    kind: ActorKind
    id: str
    run_id: UUID | None = None


class Orders(Protocol):
    async def lock_customer(self, customer_id: UUID) -> None:
        """Makes money decisions about one customer wait for each other (BR-04)."""
        ...

    async def lock_order(self, customer_id: UUID, number: str) -> Order | None: ...

    async def number(self, order_id: UUID) -> str: ...

    async def change_status(self, order_id: UUID, old: OrderStatus, new: OrderStatus) -> bool: ...


class Refunds(Protocol):
    async def find(self, refund_id: UUID) -> Refund | None: ...

    async def find_by_key(self, idempotency_key: str) -> Refund | None: ...

    async def refunded_so_far(self, order_id: UUID) -> dict[UUID, RefundedSoFar]: ...

    async def automatic_total_since(self, customer_id: UUID, since: datetime) -> int: ...

    async def add(
        self, refund: Refund, lines: tuple[RefundLine, ...], idempotency_key: str
    ) -> None: ...

    async def change_status(self, refund_id: UUID, old: RefundStatus, new: RefundStatus) -> bool:
        """Changes the status only if it still is `old`; tells whether it did."""
        ...


@dataclass(frozen=True, slots=True)
class PendingApproval:
    id: UUID
    refund: Refund
    order_number: str
    is_decided: bool


class Approvals(Protocol):
    async def add(self, refund_id: UUID, cause: ApprovalCause) -> None: ...

    async def find(self, approval_id: UUID) -> PendingApproval | None: ...

    async def decide(self, approval_id: UUID, decision: str, decided_by: str, note: str) -> bool:
        """Records the decision only if there is none yet; tells whether it did."""
        ...


class UnitOfWork(Protocol):
    @property
    def orders(self) -> Orders: ...

    @property
    def refunds(self) -> Refunds: ...

    @property
    def approvals(self) -> Approvals: ...

    @property
    def conversations(self) -> Conversations: ...

    @property
    def runs(self) -> Runs: ...

    @property
    def transcripts(self) -> Transcripts: ...

    async def record(self, actor: Actor, action: str, object_id: UUID) -> None: ...

    async def queue_job(self, kind: str, payload: dict[str, str]) -> None: ...

    async def current_time(self) -> datetime: ...


type OpenUnitOfWork = Callable[[UUID], AbstractAsyncContextManager[UnitOfWork]]
"""Opens a transaction for one sandbox. It commits unless an error is raised."""
