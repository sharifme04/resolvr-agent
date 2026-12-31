"""The agent's runs and their steps inside one transaction."""

from dataclasses import asdict
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from resolvr.application.ports.conversations import Run, Step
from resolvr.domain.conversation import RunStatus, RunUse

_QUEUE = text("""
    INSERT INTO agent_runs (id, sandbox_id, conversation_id)
    VALUES (:id, current_sandbox_id(), :conversation_id)
    ON CONFLICT (conversation_id) WHERE status IN ('queued', 'running') DO NOTHING
""")

_FIND = text("SELECT id, conversation_id, status FROM agent_runs WHERE id = :id")

# clock_timestamp: the time now, not the time when the transaction began.
_START = text("""
    UPDATE agent_runs SET status = 'running', model = :model, prompt_version = :prompt_version,
           started_at = clock_timestamp()
    WHERE id = :id AND status = 'queued'
""")

_FINISH = text("""
    UPDATE agent_runs SET status = :status, outcome = :outcome, finished_at = clock_timestamp()
    WHERE id = :id AND status IN ('queued', 'running')
""")

_ADD_STEP = text("""
    INSERT INTO run_steps (sandbox_id, run_id, kind, tool_name, outcome, duration_ms,
                           input_tokens, cached_tokens, output_tokens, cost_usd)
    VALUES (current_sandbox_id(), :run_id, :kind, :tool_name, :outcome, :duration_ms,
            :input_tokens, :cached_tokens, :output_tokens, :cost_usd)
""")

_ADD_SPEND = text("""
    INSERT INTO daily_spend (day, cost_usd) VALUES (current_date, :cost_usd)
    ON CONFLICT (day) DO UPDATE SET cost_usd = daily_spend.cost_usd + excluded.cost_usd
""")

_SPENT_TODAY = text("""
    SELECT coalesce((SELECT cost_usd FROM daily_spend WHERE day = current_date), 0)
""")

_USE = text("""
    SELECT count(run_steps.id) FILTER (WHERE kind = 'model') AS model_calls,
           count(run_steps.id) FILTER (WHERE run_steps.outcome = 'discarded') AS discarded,
           coalesce(sum(cost_usd), 0) AS cost_usd,
           clock_timestamp() - coalesce(started_at, clock_timestamp()) AS elapsed
    FROM agent_runs LEFT JOIN run_steps ON run_steps.run_id = agent_runs.id
    WHERE agent_runs.id = :id
    GROUP BY agent_runs.id
""")


class PostgresRuns:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def queue(self, conversation_id: UUID) -> UUID | None:
        run_id = uuid4()
        values = {"id": run_id, "conversation_id": conversation_id}
        is_new = (await self._connection.execute(_QUEUE, values)).rowcount == 1
        return run_id if is_new else None

    async def find(self, run_id: UUID) -> Run | None:
        row = (await self._connection.execute(_FIND, {"id": run_id})).one_or_none()
        return Run(row.id, row.conversation_id, RunStatus(row.status)) if row else None

    async def start(self, run_id: UUID, model: str, prompt_version: str) -> None:
        values = {"id": run_id, "model": model, "prompt_version": prompt_version}
        await self._connection.execute(_START, values)

    async def finish(self, run_id: UUID, status: RunStatus, outcome: str) -> None:
        values = {"id": run_id, "status": status.value, "outcome": outcome}
        await self._connection.execute(_FINISH, values)

    async def add_step(self, run_id: UUID, step: Step) -> None:
        values = asdict(step) | {"run_id": run_id, "kind": step.kind.value}
        await self._connection.execute(_ADD_STEP, values)
        if step.cost_usd:
            await self._connection.execute(_ADD_SPEND, {"cost_usd": step.cost_usd})

    async def spent_today_usd(self) -> Decimal:
        return (await self._connection.execute(_SPENT_TODAY)).scalar_one()

    async def use(self, run_id: UUID) -> RunUse:
        row = (await self._connection.execute(_USE, {"id": run_id})).one()
        return RunUse(row.model_calls, row.discarded, row.cost_usd, row.elapsed)
