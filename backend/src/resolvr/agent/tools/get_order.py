"""Tool: one order in detail."""

from datetime import UTC, datetime

from resolvr.agent.tool import (
    Tool,
    ToolContext,
    ToolInput,
    ToolResult,
    json_result,
    refusal_result,
)
from resolvr.application.ports.order_reader import OrderDetails, OrderReader
from resolvr.domain.limits import REFUND_WINDOW
from resolvr.domain.money import money_text
from resolvr.domain.refund import Refusal
from resolvr.domain.refund_rules import RefundedSoFar

DESCRIPTION = """Read one order: its lines with their line numbers, what was paid, when it was \
delivered, the last day for a refund, and earlier refunds with their status. Call it before you \
request a refund or say anything about an order."""


class GetOrderInput(ToolInput):
    order_number: str


def get_order_tool(reader: OrderReader) -> Tool[GetOrderInput]:
    async def run(context: ToolContext, asked: GetOrderInput) -> ToolResult:
        customer_id = context.conversation.customer_id
        details = await reader.find_order(context.sandbox_id, customer_id, asked.order_number)
        if details is None:
            return refusal_result(Refusal.ORDER_NOT_FOUND)
        return json_result(_order_facts(details, datetime.now(UTC)))

    return Tool("get_order", DESCRIPTION, GetOrderInput, run)


def _order_facts(details: OrderDetails, now: datetime) -> dict[str, object]:
    order = details.order
    facts: dict[str, object] = {
        "order_number": order.number,
        "status": order.status,
        "placed_on": order.placed_at.date().isoformat(),
        "lines": [
            {
                "line": number,
                "title": line.title,
                "quantity": line.quantity,
                "paid": money_text(line.paid_minor, order.currency),
                "quantity_left_to_refund": line.quantity
                - details.refunded.get(line.id, RefundedSoFar()).quantity,
            }
            for number, line in enumerate(order.lines, start=1)
        ],
        "refunds": [
            {
                "amount": money_text(refund.amount_minor, order.currency),
                "status": refund.status,
                "requested_on": refund.requested_at.date().isoformat(),
            }
            for refund in details.refunds
        ],
    }
    if order.delivered_at:
        deadline = order.delivered_at + REFUND_WINDOW
        facts |= {
            "delivered_on": order.delivered_at.date().isoformat(),
            "refund_possible_until": deadline.date().isoformat(),
            "is_refund_time_over": now > deadline,
        }
    return facts
