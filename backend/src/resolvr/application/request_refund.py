"""Asking for a refund of named order lines."""

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from resolvr.application.ports.unit_of_work import OpenUnitOfWork
from resolvr.application.record_refund import RefundOrigin, record_refund
from resolvr.domain.refund import Refund, Refusal
from resolvr.domain.refund_rules import order_refusal, refund_lines


@dataclass(frozen=True, slots=True)
class OrderAddress:
    """An order as its own customer names it (BR-01)."""

    sandbox_id: UUID
    customer_id: UUID
    order_number: str


async def request_refund(
    open_work: OpenUnitOfWork,
    address: OrderAddress,
    quantities: Mapping[UUID, int],
    origin: RefundOrigin,
) -> Refund | Refusal:
    async with open_work(address.sandbox_id) as work:
        await work.orders.lock_customer(address.customer_id)
        if existing := await work.refunds.find_by_key(origin.idempotency_key):
            return existing
        order = await work.orders.lock_order(address.customer_id, address.order_number)
        if order is None:
            return Refusal.ORDER_NOT_FOUND
        if refusal := order_refusal(order, await work.current_time()):
            return refusal
        lines = refund_lines(order, quantities, await work.refunds.refunded_so_far(order.id))
        if isinstance(lines, Refusal):
            return lines
        return await record_refund(work, order, lines, origin)
