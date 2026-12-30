"""Tool: the customer's recent orders."""

from resolvr.agent.tool import Tool, ToolContext, ToolInput, ToolResult, json_result
from resolvr.application.ports.order_reader import OrderReader
from resolvr.domain.money import money_text

DESCRIPTION = """List this customer's orders, newest first, with status, products and the amount \
paid. Use it when the customer does not give an order number."""


class ListOrdersInput(ToolInput):
    pass


def list_orders_tool(reader: OrderReader) -> Tool[ListOrdersInput]:
    async def run(context: ToolContext, _: ListOrdersInput) -> ToolResult:
        orders = await reader.list_orders(context.sandbox_id, context.conversation.customer_id)
        return json_result(
            [
                {
                    "order_number": order.number,
                    "status": order.status,
                    "placed_on": order.placed_at.date().isoformat(),
                    "paid": money_text(order.paid_minor, order.currency),
                    "products": [line.title for line in order.lines],
                }
                for order in orders
            ]
        )

    return Tool("list_orders", DESCRIPTION, ListOrdersInput, run)
