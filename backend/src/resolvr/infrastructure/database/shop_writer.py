"""Writes a whole shop into a new sandbox."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from resolvr.domain.shop import Shop

_INSERT_CUSTOMER = text("""
    INSERT INTO customers (id, sandbox_id, name, language)
    VALUES (:id, :sandbox_id, :name, :language)
""")

_INSERT_ORDER = text("""
    INSERT INTO orders
        (id, sandbox_id, customer_id, number, status, currency, paid_minor, placed_at, delivered_at)
    VALUES
        (:id, :sandbox_id, :customer_id, :number, :status, :currency, :paid_minor, :placed_at,
         :delivered_at)
""")

_INSERT_ORDER_LINE = text("""
    INSERT INTO order_lines (id, sandbox_id, order_id, position, title, quantity, paid_minor)
    VALUES (:id, :sandbox_id, :order_id, :position, :title, :quantity, :paid_minor)
""")


async def insert_shop(connection: AsyncConnection, sandbox_id: UUID, shop: Shop) -> None:
    customers = [
        {
            "id": customer.id,
            "sandbox_id": sandbox_id,
            "name": customer.name,
            "language": customer.language.value,
        }
        for customer in shop.customers
    ]
    orders = [
        {
            "id": order.id,
            "sandbox_id": sandbox_id,
            "customer_id": order.customer_id,
            "number": order.number,
            "status": order.status.value,
            "currency": order.currency,
            "paid_minor": order.paid_minor,
            "placed_at": order.placed_at,
            "delivered_at": order.delivered_at,
        }
        for order in shop.orders
    ]
    await connection.execute(_INSERT_CUSTOMER, customers)
    await connection.execute(_INSERT_ORDER, orders)
    await connection.execute(_INSERT_ORDER_LINE, _line_rows(sandbox_id, shop))


def _line_rows(sandbox_id: UUID, shop: Shop) -> list[dict[str, object]]:
    return [
        {
            "id": line.id,
            "sandbox_id": sandbox_id,
            "order_id": order.id,
            "position": position,
            "title": line.title,
            "quantity": line.quantity,
            "paid_minor": line.paid_minor,
        }
        for order in shop.orders
        for position, line in enumerate(order.lines, start=1)
    ]
