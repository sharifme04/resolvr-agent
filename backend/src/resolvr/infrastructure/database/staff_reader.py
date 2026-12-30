"""The staff's inbox, the agent's runs and the numbers, read in one sandbox."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.ports.conversations import StepKind
from resolvr.application.ports.staff_reader import InboxEntry, Metrics, ReadRun, ReadStep
from resolvr.domain.conversation import ConversationStatus, HandoverReason, RunStatus
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction

# Whoever waits for a person comes first; then the newest.
_INBOX = text("""
    SELECT conversations.id, customers.name, conversations.status, handover_reason,
           coalesce(handover_summary, '') AS handover_summary, last.body, last.created_at
    FROM conversations
    JOIN customers ON customers.id = conversations.customer_id
    JOIN LATERAL (SELECT body, created_at FROM messages
                  WHERE conversation_id = conversations.id
                  ORDER BY sequence DESC LIMIT 1) AS last ON true
    WHERE conversations.sandbox_id = :sandbox_id
    ORDER BY conversations.status = 'with_staff' DESC, last.created_at DESC
    LIMIT 100
""")

_RUNS = text("""
    SELECT id, status, outcome, model, started_at, finished_at,
           (SELECT coalesce(json_agg(json_build_array(
                       kind, tool_name, outcome, duration_ms, input_tokens, cached_tokens,
                       output_tokens, cost_usd::text) ORDER BY sequence), '[]')
            FROM run_steps WHERE run_id = agent_runs.id) AS steps
    FROM agent_runs
    WHERE sandbox_id = :sandbox_id AND conversation_id = :conversation_id
    ORDER BY created_at DESC
    LIMIT 50
""")

_METRICS = text("""
    WITH counted AS (
        SELECT handover_reason IS NOT NULL AS is_handed_over,
               EXISTS (SELECT FROM messages WHERE conversation_id = conversations.id
                       AND author = 'agent') AS is_answered,
               EXISTS (SELECT FROM refunds JOIN approvals ON refund_id = refunds.id
                       WHERE conversation_id = conversations.id) AS is_decided_by_staff
        FROM conversations
        WHERE sandbox_id = :sandbox_id
          AND EXISTS (SELECT FROM messages WHERE conversation_id = conversations.id
                      AND author = 'customer')
    )
    SELECT count(*) AS conversations,
           count(*) FILTER (
               WHERE is_answered AND NOT is_handed_over AND NOT is_decided_by_staff
           ) AS resolved_by_agent,
           count(*) FILTER (WHERE is_handed_over) AS handed_over,
           (SELECT coalesce(sum(cost_usd), 0) FROM run_steps
            WHERE sandbox_id = :sandbox_id) AS cost_usd,
           (SELECT percentile_cont(0.5) WITHIN GROUP (
                       ORDER BY extract(epoch FROM finished_at - started_at)::float8)
            FROM agent_runs WHERE sandbox_id = :sandbox_id
              AND status = 'succeeded') AS median_run_seconds
    FROM counted
""")


class PostgresStaffReader:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def inbox(self, sandbox_id: UUID) -> list[InboxEntry]:
        async with sandbox_transaction(self._engine, sandbox_id) as connection:
            rows = await connection.execute(_INBOX, {"sandbox_id": sandbox_id})
            return [
                InboxEntry(
                    id=row.id,
                    customer_name=row.name,
                    status=ConversationStatus(row.status),
                    handover_reason=HandoverReason(row.handover_reason)
                    if row.handover_reason
                    else None,
                    handover_summary=row.handover_summary,
                    last_message=row.body,
                    last_message_at=row.created_at,
                )
                for row in rows
            ]

    async def runs(self, sandbox_id: UUID, conversation_id: UUID) -> list[ReadRun]:
        values = {"sandbox_id": sandbox_id, "conversation_id": conversation_id}
        async with sandbox_transaction(self._engine, sandbox_id) as connection:
            rows = await connection.execute(_RUNS, values)
            return [
                ReadRun(
                    id=row.id,
                    status=RunStatus(row.status),
                    outcome=row.outcome,
                    model=row.model,
                    started_at=row.started_at,
                    finished_at=row.finished_at,
                    steps=tuple(
                        ReadStep(StepKind(kind), *numbers, cost_usd=Decimal(cost))
                        for kind, *numbers, cost in row.steps
                    ),
                )
                for row in rows
            ]

    async def metrics(self, sandbox_id: UUID) -> Metrics:
        async with sandbox_transaction(self._engine, sandbox_id) as connection:
            row = (await connection.execute(_METRICS, {"sandbox_id": sandbox_id})).one()
        return Metrics(
            conversations=row.conversations,
            resolved_by_agent=row.resolved_by_agent,
            handed_over=row.handed_over,
            cost_usd=row.cost_usd,
            median_run_seconds=row.median_run_seconds,
        )
