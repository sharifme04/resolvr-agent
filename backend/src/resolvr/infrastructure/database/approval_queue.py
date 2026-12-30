"""The open approvals of a sandbox, oldest first."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.ports.approval_queue import QueuedApproval, QueuedLine
from resolvr.domain.refund import ApprovalCause
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction

_LIST_OPEN = text("""
    SELECT approvals.id, approvals.refund_id, approvals.cause, approvals.created_at,
           orders.number, customers.name, refunds.amount_minor, refunds.currency, refunds.reason,
           (SELECT json_agg(json_build_array(
                       order_lines.title, refund_lines.quantity, refund_lines.amount_minor)
                   ORDER BY order_lines.position)
            FROM refund_lines JOIN order_lines ON order_lines.id = refund_lines.order_line_id
            WHERE refund_lines.refund_id = refunds.id) AS lines
    FROM approvals
    JOIN refunds ON refunds.id = approvals.refund_id
    JOIN orders ON orders.id = refunds.order_id
    JOIN customers ON customers.id = refunds.customer_id
    WHERE approvals.sandbox_id = :sandbox_id AND approvals.decision IS NULL
    ORDER BY approvals.created_at
    LIMIT 100
""")


class PostgresApprovalQueue:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def list_open(self, sandbox_id: UUID) -> list[QueuedApproval]:
        async with sandbox_transaction(self._engine, sandbox_id) as connection:
            rows = await connection.execute(_LIST_OPEN, {"sandbox_id": sandbox_id})
            return [
                QueuedApproval(
                    id=row.id,
                    refund_id=row.refund_id,
                    order_number=row.number,
                    customer_name=row.name,
                    amount_minor=row.amount_minor,
                    currency=row.currency,
                    reason=row.reason,
                    cause=ApprovalCause(row.cause),
                    requested_at=row.created_at,
                    lines=tuple(QueuedLine(*line) for line in row.lines),
                )
                for row in rows
            ]
