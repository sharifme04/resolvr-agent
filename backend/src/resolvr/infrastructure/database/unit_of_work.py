"""One transaction inside one sandbox."""

import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from resolvr.application.ports.unit_of_work import Actor, OpenUnitOfWork, UnitOfWork
from resolvr.infrastructure.database.approvals import PostgresApprovals
from resolvr.infrastructure.database.orders import PostgresOrders
from resolvr.infrastructure.database.refunds import PostgresRefunds
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction

_INSERT_AUDIT_EVENT = text("""
    INSERT INTO audit_events (sandbox_id, actor_kind, actor_id, action, object_id, run_id)
    VALUES (current_sandbox_id(), :actor_kind, :actor_id, :action, :object_id, :run_id)
""")

_INSERT_JOB = text("""
    INSERT INTO outbox_jobs (sandbox_id, kind, payload)
    VALUES (current_sandbox_id(), :kind, CAST(:payload AS jsonb))
""")


class PostgresUnitOfWork:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection
        self.orders = PostgresOrders(connection)
        self.refunds = PostgresRefunds(connection)
        self.approvals = PostgresApprovals(connection)

    async def record(self, actor: Actor, action: str, object_id: UUID) -> None:
        values = {
            "actor_kind": actor.kind.value,
            "actor_id": actor.id,
            "run_id": actor.run_id,
            "action": action,
            "object_id": object_id,
        }
        await self._connection.execute(_INSERT_AUDIT_EVENT, values)

    async def queue_job(self, kind: str, payload: dict[str, str]) -> None:
        values = {"kind": kind, "payload": json.dumps(payload)}
        await self._connection.execute(_INSERT_JOB, values)

    async def current_time(self) -> datetime:
        return (await self._connection.execute(text("SELECT now()"))).scalar_one()


def unit_of_work_opener(engine: AsyncEngine) -> OpenUnitOfWork:
    @asynccontextmanager
    async def open_work(sandbox_id: UUID) -> AsyncGenerator[UnitOfWork]:
        async with sandbox_transaction(engine, sandbox_id) as connection:
            yield PostgresUnitOfWork(connection)

    return open_work
