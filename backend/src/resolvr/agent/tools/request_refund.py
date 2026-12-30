"""Tool: asking for a refund."""

from collections import Counter
from uuid import UUID

from resolvr.agent.tool import Tool, ToolContext, ToolInput, ToolResult, refusal_result
from resolvr.agent.tools.order_action import order_address, refund_origin, refund_result
from resolvr.application.ports.order_reader import OrderReader
from resolvr.application.ports.unit_of_work import OpenUnitOfWork
from resolvr.application.request_refund import request_refund
from resolvr.domain.refund import Refusal
from resolvr.domain.shop import Order

DESCRIPTION = """Request a refund for named lines of an order. Call it only when the customer has \
said what is wrong, you know which product and how many pieces are affected, and the policy allows \
a refund for that reason. The system computes the amount and decides whether the refund is \
approved at once or waits for staff; you cannot influence either. `reason` is read by staff: say \
in one English sentence what the customer reported."""


class RefundLineInput(ToolInput):
    line: int
    quantity: int


class RequestRefundInput(ToolInput):
    order_number: str
    lines: list[RefundLineInput]
    reason: str


def request_refund_tool(open_work: OpenUnitOfWork, reader: OrderReader) -> Tool[RequestRefundInput]:
    async def run(context: ToolContext, asked: RequestRefundInput) -> ToolResult:
        customer_id = context.conversation.customer_id
        details = await reader.find_order(context.sandbox_id, customer_id, asked.order_number)
        if details is None:
            return refusal_result(Refusal.ORDER_NOT_FOUND)
        quantities = _quantities(details.order, asked.lines)
        if quantities is None:
            return refusal_result(Refusal.LINE_NOT_IN_ORDER)
        address = order_address(context, asked.order_number)
        origin = refund_origin(context, asked.reason)
        return refund_result(await request_refund(open_work, address, quantities, origin))

    return Tool("request_refund", DESCRIPTION, RequestRefundInput, run)


def _quantities(order: Order, asked: list[RefundLineInput]) -> dict[UUID, int] | None:
    """Turns line numbers into ids. `None` when a line does not exist."""
    quantities: Counter[UUID] = Counter()
    for refund_line in asked:
        if not 1 <= refund_line.line <= len(order.lines):
            return None
        quantities[order.lines[refund_line.line - 1].id] += refund_line.quantity
    return dict(quantities)
