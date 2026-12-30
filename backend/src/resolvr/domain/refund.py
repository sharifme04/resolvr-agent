"""A refund: money going back for named order lines."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class RefundStatus(StrEnum):
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    SENDING = "sending"
    PAID = "paid"
    FAILED = "failed"


class ApprovalCause(StrEnum):
    """Why the agent may not pay a refund by itself."""

    ABOVE_AUTO_LIMIT = "above_auto_limit"
    ABOVE_30_DAY_LIMIT = "above_30_day_limit"


class Refusal(StrEnum):
    """Why an order action is not allowed."""

    ORDER_NOT_FOUND = "ORDER_NOT_FOUND"
    ORDER_NOT_DELIVERED = "ORDER_NOT_DELIVERED"
    ORDER_ALREADY_SHIPPED = "ORDER_ALREADY_SHIPPED"
    ORDER_ALREADY_CANCELLED = "ORDER_ALREADY_CANCELLED"
    REFUND_WINDOW_CLOSED = "REFUND_WINDOW_CLOSED"
    LINE_NOT_IN_ORDER = "LINE_NOT_IN_ORDER"
    QUANTITY_NOT_AVAILABLE = "QUANTITY_NOT_AVAILABLE"
    NOTHING_TO_REFUND = "NOTHING_TO_REFUND"


@dataclass(frozen=True, slots=True)
class RefundLine:
    order_line_id: UUID
    quantity: int
    amount_minor: int


@dataclass(frozen=True, slots=True)
class Refund:
    id: UUID
    customer_id: UUID
    order_id: UUID
    amount_minor: int
    currency: str
    reason: str
    status: RefundStatus
    is_automatic: bool
    created_at: datetime
    conversation_id: UUID | None = None
    """Where the customer asked for it, and hears about it."""
