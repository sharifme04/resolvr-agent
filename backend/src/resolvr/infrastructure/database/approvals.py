"""Staff approvals inside one transaction."""

from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from resolvr.application.ports.unit_of_work import PendingApproval
from resolvr.domain.refund import ApprovalCause
from resolvr.infrastructure.database.refunds import REFUND_COLUMNS, refund_from_row

_INSERT = text("""
    INSERT INTO approvals (id, sandbox_id, refund_id, cause)
    VALUES (:id, current_sandbox_id(), :refund_id, :cause)
""")

_FIND = text(f"""
    SELECT approvals.decision, orders.number AS order_number, {REFUND_COLUMNS}
    FROM approvals
    JOIN refunds ON refunds.id = approvals.refund_id
    JOIN orders ON orders.id = refunds.order_id
    WHERE approvals.id = :id
""")  # noqa: S608 - constant text

_DECIDE = text("""
    UPDATE approvals
    SET decision = :decision, decided_by = :decided_by, decided_at = now(), note = :note
    WHERE id = :id AND decision IS NULL
""")


class PostgresApprovals:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def add(self, refund_id: UUID, cause: ApprovalCause) -> None:
        values = {"id": uuid4(), "refund_id": refund_id, "cause": cause.value}
        await self._connection.execute(_INSERT, values)

    async def find(self, approval_id: UUID) -> PendingApproval | None:
        row = (await self._connection.execute(_FIND, {"id": approval_id})).one_or_none()
        if row is None:
            return None
        return PendingApproval(
            approval_id, refund_from_row(row), row.order_number, row.decision is not None
        )

    async def decide(self, approval_id: UUID, decision: str, decided_by: str, note: str) -> bool:
        values = {"id": approval_id, "decision": decision, "decided_by": decided_by, "note": note}
        return (await self._connection.execute(_DECIDE, values)).rowcount == 1
