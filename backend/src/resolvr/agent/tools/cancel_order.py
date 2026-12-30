"""Tool: cancelling an order that has not shipped."""

from resolvr.agent.tool import Tool, ToolContext, ToolInput, ToolResult
from resolvr.agent.tools.order_action import order_address, refund_origin, refund_result
from resolvr.application.cancel_order import cancel_order
from resolvr.application.ports.unit_of_work import OpenUnitOfWork

DESCRIPTION = """Cancel a whole order that has not shipped (status `placed`) and request the \
refund of everything paid for it. This cannot be undone, so call it only when the customer clearly \
asked to cancel this order. `reason` is read by staff: one English sentence."""


class CancelOrderInput(ToolInput):
    order_number: str
    reason: str


def cancel_order_tool(open_work: OpenUnitOfWork) -> Tool[CancelOrderInput]:
    async def run(context: ToolContext, asked: CancelOrderInput) -> ToolResult:
        address = order_address(context, asked.order_number)
        origin = refund_origin(context, asked.reason)
        return refund_result(await cancel_order(open_work, address, origin))

    return Tool("cancel_order", DESCRIPTION, CancelOrderInput, run)
