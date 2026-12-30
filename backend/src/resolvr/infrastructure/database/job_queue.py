"""Background jobs in PostgreSQL."""

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction

_CLAIM = text("SELECT id, sandbox_id, kind, payload, attempts FROM claim_outbox_job(:lease)")
_FINISH = text("UPDATE outbox_jobs SET finished_at = now() WHERE id = :id")
_POSTPONE = text("UPDATE outbox_jobs SET run_after = now() + :delay WHERE id = :id")


@dataclass(frozen=True, slots=True)
class Job:
    id: UUID
    sandbox_id: UUID
    kind: str
    payload: dict[str, str]
    attempts: int


class JobQueue:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def claim(self, lease: timedelta) -> Job | None:
        """Takes a due job. If it is not finished within the lease, it is due again."""
        async with self._engine.begin() as connection:
            row = (await connection.execute(_CLAIM, {"lease": lease})).one_or_none()
        return Job(row.id, row.sandbox_id, row.kind, row.payload, row.attempts) if row else None

    async def finish(self, job: Job) -> None:
        async with sandbox_transaction(self._engine, job.sandbox_id) as connection:
            await connection.execute(_FINISH, {"id": job.id})

    async def postpone(self, job: Job, delay: timedelta) -> None:
        async with sandbox_transaction(self._engine, job.sandbox_id) as connection:
            await connection.execute(_POSTPONE, {"id": job.id, "delay": delay})
