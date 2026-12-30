"""Reading a customer's own orders."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from resolvr.domain.refund import RefundStatus
from resolvr.domain.refund_rules import RefundedSoFar
from resolvr.domain.shop import Order


@dataclass(frozen=True, slots=True)
class EarlierRefund:
    amount_minor: int
    status: RefundStatus
    requested_at: datetime


@dataclass(frozen=True, slots=True)
class OrderDetails:
    order: Order
    refunded: dict[UUID, RefundedSoFar]
    refunds: tuple[EarlierRefund, ...]


class OrderReader(Protocol):
    async def list_orders(self, sandbox_id: UUID, customer_id: UUID) -> list[Order]:
        """Newest first."""
        ...

    async def find_order(
        self, sandbox_id: UUID, customer_id: UUID, number: str
    ) -> OrderDetails | None: ...
