"""Cancelling an order that has not shipped, and giving its money back (BR-06)."""

from resolvr.application.ports.unit_of_work import OpenUnitOfWork
from resolvr.application.record_refund import RefundOrigin, record_refund
from resolvr.application.request_refund import OrderAddress
from resolvr.domain.refund import Refund, Refusal
from resolvr.domain.refund_rules import cancellation_refusal, refund_lines
from resolvr.domain.shop import OrderStatus


async def cancel_order(
    open_work: OpenUnitOfWork, address: OrderAddress, origin: RefundOrigin
) -> Refund | Refusal:
    async with open_work(address.sandbox_id) as work:
        await work.orders.lock_customer(address.customer_id)
        if existing := await work.refunds.find_by_key(origin.idempotency_key):
            return existing
        order = await work.orders.lock_order(address.customer_id, address.order_number)
        if order is None:
            return Refusal.ORDER_NOT_FOUND
        if refusal := cancellation_refusal(order):
            return refusal
        # An order that has not shipped was never delivered, so nothing was refunded yet.
        lines = refund_lines(order, {line.id: line.quantity for line in order.lines}, {})
        if isinstance(lines, Refusal):
            return lines
        await work.orders.change_status(order.id, OrderStatus.PLACED, OrderStatus.CANCELLED)
        await work.record(origin.actor, "order_cancelled", order.id)
        return await record_refund(work, order, lines, origin)
