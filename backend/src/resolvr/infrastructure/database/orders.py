"""Orders inside one transaction."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from resolvr.domain.shop import Order, OrderLine, OrderStatus

# An advisory lock, because the app has no right to change customers, and PostgreSQL
# lets only a role that may change a row lock it.
_LOCK_CUSTOMER = text("SELECT pg_advisory_xact_lock(hashtextextended(:customer_id, 0))")

_LOCK_ORDER = text("""
    SELECT id, customer_id, number, status, currency, placed_at, delivered_at FROM orders
    WHERE customer_id = :customer_id AND number = :number
    FOR UPDATE
""")

_LIST_LINES = text("""
    SELECT id, title, quantity, paid_minor FROM order_lines
    WHERE order_id = :order_id ORDER BY position
""")

_NUMBER = text("SELECT number FROM orders WHERE id = :id")

_CHANGE_STATUS = text("UPDATE orders SET status = :new WHERE id = :id AND status = :old")


class PostgresOrders:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def lock_customer(self, customer_id: UUID) -> None:
        await self._connection.execute(_LOCK_CUSTOMER, {"customer_id": str(customer_id)})

    async def lock_order(self, customer_id: UUID, number: str) -> Order | None:
        values = {"customer_id": customer_id, "number": number}
        row = (await self._connection.execute(_LOCK_ORDER, values)).one_or_none()
        if row is None:
            return None
        lines = await self._connection.execute(_LIST_LINES, {"order_id": row.id})
        return Order(
            id=row.id,
            customer_id=row.customer_id,
            number=row.number,
            status=OrderStatus(row.status),
            currency=row.currency,
            placed_at=row.placed_at,
            delivered_at=row.delivered_at,
            lines=tuple(OrderLine(x.id, x.title, x.quantity, x.paid_minor) for x in lines),
        )

    async def number(self, order_id: UUID) -> str:
        return (await self._connection.execute(_NUMBER, {"id": order_id})).scalar_one()

    async def change_status(self, order_id: UUID, old: OrderStatus, new: OrderStatus) -> bool:
        values = {"id": order_id, "old": old.value, "new": new.value}
        return (await self._connection.execute(_CHANGE_STATUS, values)).rowcount == 1
