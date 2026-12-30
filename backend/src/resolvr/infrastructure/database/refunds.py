"""Refunds inside one transaction."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncConnection

from resolvr.domain.refund import Refund, RefundLine, RefundStatus
from resolvr.domain.refund_rules import RefundedSoFar

REFUND_COLUMNS = """
    refunds.id, refunds.customer_id, refunds.order_id, refunds.amount_minor, refunds.currency,
    refunds.reason, refunds.status, refunds.is_automatic, refunds.created_at,
    refunds.conversation_id
"""

_FIND = text(f"SELECT {REFUND_COLUMNS} FROM refunds WHERE id = :id")  # noqa: S608 - constant text
_FIND_BY_KEY = text(
    f"SELECT {REFUND_COLUMNS} FROM refunds WHERE idempotency_key = :key"  # noqa: S608 - constant text
)

# A refund that waits or is on its way counts too (BR-03). Rejected and failed ones do not.
_REFUNDED_SO_FAR = text("""
    SELECT order_line_id, sum(quantity)::bigint AS quantity,
           sum(refund_lines.amount_minor)::bigint AS amount_minor
    FROM refund_lines JOIN refunds ON refunds.id = refund_lines.refund_id
    WHERE order_id = :order_id AND status NOT IN ('rejected', 'failed')
    GROUP BY order_line_id
""")

_AUTOMATIC_TOTAL = text("""
    SELECT coalesce(sum(amount_minor), 0)::bigint FROM refunds
    WHERE customer_id = :customer_id AND created_at >= :since
      AND is_automatic AND status <> 'failed'
""")

_INSERT = text("""
    INSERT INTO refunds
        (id, sandbox_id, created_at, customer_id, order_id, amount_minor, currency, reason,
         status, is_automatic, idempotency_key, conversation_id)
    VALUES
        (:id, current_sandbox_id(), :created_at, :customer_id, :order_id, :amount_minor,
         :currency, :reason, :status, :is_automatic, :idempotency_key, :conversation_id)
""")

_INSERT_LINE = text("""
    INSERT INTO refund_lines (refund_id, order_line_id, sandbox_id, quantity, amount_minor)
    VALUES (:refund_id, :order_line_id, current_sandbox_id(), :quantity, :amount_minor)
""")

_CHANGE_STATUS = text("UPDATE refunds SET status = :new WHERE id = :id AND status = :old")


# Any: SQLAlchemy cannot know the columns of a text query.
def refund_from_row(row: Row[Any]) -> Refund:
    return Refund(
        id=row.id,
        customer_id=row.customer_id,
        order_id=row.order_id,
        amount_minor=row.amount_minor,
        currency=row.currency,
        reason=row.reason,
        status=RefundStatus(row.status),
        is_automatic=row.is_automatic,
        created_at=row.created_at,
        conversation_id=row.conversation_id,
    )


class PostgresRefunds:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def find(self, refund_id: UUID) -> Refund | None:
        row = (await self._connection.execute(_FIND, {"id": refund_id})).one_or_none()
        return refund_from_row(row) if row else None

    async def find_by_key(self, idempotency_key: str) -> Refund | None:
        found = await self._connection.execute(_FIND_BY_KEY, {"key": idempotency_key})
        row = found.one_or_none()
        return refund_from_row(row) if row else None

    async def refunded_so_far(self, order_id: UUID) -> dict[UUID, RefundedSoFar]:
        rows = await self._connection.execute(_REFUNDED_SO_FAR, {"order_id": order_id})
        return {row.order_line_id: RefundedSoFar(row.quantity, row.amount_minor) for row in rows}

    async def automatic_total_since(self, customer_id: UUID, since: datetime) -> int:
        values = {"customer_id": customer_id, "since": since}
        return (await self._connection.execute(_AUTOMATIC_TOTAL, values)).scalar_one()

    async def add(
        self, refund: Refund, lines: tuple[RefundLine, ...], idempotency_key: str
    ) -> None:
        values = {
            "id": refund.id,
            "created_at": refund.created_at,
            "customer_id": refund.customer_id,
            "order_id": refund.order_id,
            "amount_minor": refund.amount_minor,
            "currency": refund.currency,
            "reason": refund.reason,
            "status": refund.status.value,
            "is_automatic": refund.is_automatic,
            "idempotency_key": idempotency_key,
            "conversation_id": refund.conversation_id,
        }
        await self._connection.execute(_INSERT, values)
        rows = [
            {
                "refund_id": refund.id,
                "order_line_id": line.order_line_id,
                "quantity": line.quantity,
                "amount_minor": line.amount_minor,
            }
            for line in lines
        ]
        await self._connection.execute(_INSERT_LINE, rows)

    async def change_status(self, refund_id: UUID, old: RefundStatus, new: RefundStatus) -> bool:
        values = {"id": refund_id, "old": old.value, "new": new.value}
        return (await self._connection.execute(_CHANGE_STATUS, values)).rowcount == 1
