"""A customer's own orders, read without locking them."""

from collections.abc import Mapping
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from resolvr.application.ports.order_reader import EarlierRefund, OrderDetails
from resolvr.domain.refund import RefundStatus
from resolvr.domain.shop import Order, OrderLine, OrderStatus
from resolvr.infrastructure.database.refunds import PostgresRefunds
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction

_READ_ORDERS = text("""
    SELECT id, customer_id, number, status, currency, placed_at, delivered_at,
           (SELECT json_agg(json_build_array(line.id, line.title, line.quantity, line.paid_minor)
                            ORDER BY line.position)
            FROM order_lines AS line WHERE line.order_id = orders.id) AS lines
    FROM orders
    WHERE sandbox_id = :sandbox_id AND customer_id = :customer_id
      AND (CAST(:number AS text) IS NULL OR number = :number)
    ORDER BY placed_at DESC
    LIMIT 20
""")

_READ_REFUNDS = text("""
    SELECT amount_minor, status, created_at FROM refunds
    WHERE order_id = :order_id ORDER BY created_at LIMIT 50
""")


class PostgresOrderReader:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def list_orders(self, sandbox_id: UUID, customer_id: UUID) -> list[Order]:
        values = {"sandbox_id": sandbox_id, "customer_id": customer_id, "number": None}
        async with sandbox_transaction(self._engine, sandbox_id) as connection:
            return await _read_orders(connection, values)

    async def find_order(
        self, sandbox_id: UUID, customer_id: UUID, number: str
    ) -> OrderDetails | None:
        values = {"sandbox_id": sandbox_id, "customer_id": customer_id, "number": number}
        async with sandbox_transaction(self._engine, sandbox_id) as connection:
            orders = await _read_orders(connection, values)
            if not orders:
                return None
            refunded = await PostgresRefunds(connection).refunded_so_far(orders[0].id)
            rows = await connection.execute(_READ_REFUNDS, {"order_id": orders[0].id})
            refunds = tuple(
                EarlierRefund(row.amount_minor, RefundStatus(row.status), row.created_at)
                for row in rows
            )
        return OrderDetails(orders[0], refunded, refunds)


async def _read_orders(connection: AsyncConnection, values: Mapping[str, object]) -> list[Order]:
    return [
        Order(
            id=row.id,
            customer_id=row.customer_id,
            number=row.number,
            status=OrderStatus(row.status),
            currency=row.currency,
            placed_at=row.placed_at,
            delivered_at=row.delivered_at,
            lines=tuple(
                OrderLine(UUID(line_id), title, quantity, paid_minor)
                for line_id, title, quantity, paid_minor in row.lines
            ),
        )
        for row in await connection.execute(_READ_ORDERS, values)
    ]
