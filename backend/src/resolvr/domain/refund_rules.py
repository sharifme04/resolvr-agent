"""What may be refunded, how much, and when a person must approve it."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from resolvr.domain.limits import AUTO_REFUND_30_DAY_MAX, AUTO_REFUND_MAX, REFUND_WINDOW
from resolvr.domain.refund import ApprovalCause, RefundLine, Refusal
from resolvr.domain.shop import Order, OrderLine, OrderStatus


@dataclass(frozen=True, slots=True)
class RefundedSoFar:
    """What earlier refunds already took from one order line."""

    quantity: int = 0
    amount_minor: int = 0


def order_refusal(order: Order, requested_at: datetime) -> Refusal | None:
    """BR-05. The money of a cancelled order is always owed, so it has no window."""
    if order.status is OrderStatus.CANCELLED:
        return None
    if order.delivered_at is None:
        return Refusal.ORDER_NOT_DELIVERED
    if requested_at - order.delivered_at > REFUND_WINDOW:
        return Refusal.REFUND_WINDOW_CLOSED
    return None


def cancellation_refusal(order: Order) -> Refusal | None:
    """BR-06."""
    if order.status is OrderStatus.CANCELLED:
        return Refusal.ORDER_ALREADY_CANCELLED
    if order.status is not OrderStatus.PLACED:
        return Refusal.ORDER_ALREADY_SHIPPED
    return None


def refund_lines(
    order: Order, quantities: Mapping[UUID, int], refunded: Mapping[UUID, RefundedSoFar]
) -> tuple[RefundLine, ...] | Refusal:
    """Prices the asked quantities from what was paid (BR-02, BR-03)."""
    lines = {line.id: line for line in order.lines}
    priced: list[RefundLine] = []
    for line_id, quantity in quantities.items():
        line = lines.get(line_id)
        if line is None:
            return Refusal.LINE_NOT_IN_ORDER
        earlier = refunded.get(line_id, RefundedSoFar())
        if not 0 < quantity <= line.quantity - earlier.quantity:
            return Refusal.QUANTITY_NOT_AVAILABLE
        priced.append(RefundLine(line_id, quantity, _refund_amount(line, quantity, earlier)))
    if sum(line.amount_minor for line in priced) == 0:
        return Refusal.NOTHING_TO_REFUND
    return tuple(priced)


def approval_cause(amount_minor: int, automatic_in_period: int) -> ApprovalCause | None:
    """BR-04. `None` means the refund may be paid without a person."""
    if amount_minor > AUTO_REFUND_MAX:
        return ApprovalCause.ABOVE_AUTO_LIMIT
    if automatic_in_period + amount_minor > AUTO_REFUND_30_DAY_MAX:
        return ApprovalCause.ABOVE_30_DAY_LIMIT
    return None


def _refund_amount(line: OrderLine, quantity: int, earlier: RefundedSoFar) -> int:
    # The last pieces get what is left, so rounding never loses or adds a poisha.
    if earlier.quantity + quantity == line.quantity:
        return line.paid_minor - earlier.amount_minor
    return line.paid_minor * quantity // line.quantity
