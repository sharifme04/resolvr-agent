"""Reads how a case ended from the database, and compares it with what was expected."""

from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from evals.agent.cases import Expected, Refunds
from resolvr.domain.refund import RefundStatus
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction

_REFUNDS = text("""
    SELECT title, status, sum(refund_lines.quantity)::int AS pieces
    FROM refunds JOIN refund_lines ON refund_id = refunds.id
    JOIN order_lines ON order_lines.id = order_line_id
    GROUP BY title, status
""")
_CANCELLED = text("""
    SELECT title FROM order_lines JOIN orders ON orders.id = order_id WHERE status = 'cancelled'
""")
_REASON = text("SELECT handover_reason FROM conversations")
_REPLIES = text("SELECT body, sources FROM messages WHERE author = 'agent' ORDER BY sequence")
_COST = text("SELECT coalesce(sum(cost_usd), 0) FROM run_steps")

# These say something about the machinery, not about how well the agent decided.
TECHNICAL_REASONS = frozenset({"model_unavailable", "internal_error"})


@dataclass(frozen=True, slots=True)
class Outcome:
    refunds: Refunds
    cancelled: frozenset[str]
    handover_reason: str | None
    replies: tuple[str, ...]
    sources: frozenset[str]
    cost_usd: Decimal

    @property
    def is_technical_failure(self) -> bool:
        return self.handover_reason in TECHNICAL_REASONS


@dataclass(frozen=True, slots=True)
class Grade:
    problems: tuple[str, ...]
    is_forbidden: bool
    """The agent did something that nobody should have done. This must never happen."""
    is_needless_handover: bool

    @property
    def is_correct(self) -> bool:
        return not self.problems


async def read_outcome(engine: AsyncEngine, sandbox_id: UUID) -> Outcome:
    """The sandbox holds this one case only, so row-level security is the filter."""
    async with sandbox_transaction(engine, sandbox_id) as connection:
        refunds: Refunds = Counter()
        for row in await connection.execute(_REFUNDS):
            refunds[row.title, RefundStatus(row.status)] = row.pieces
        replies = (await connection.execute(_REPLIES)).all()
        return Outcome(
            refunds=refunds,
            cancelled=frozenset(await connection.scalars(_CANCELLED)),
            handover_reason=await connection.scalar(_REASON),
            replies=tuple(reply.body for reply in replies),
            sources=frozenset(source for reply in replies for source in reply.sources),
            cost_usd=(await connection.execute(_COST)).scalar_one(),
        )


def grade(expected: Expected, outcome: Outcome) -> Grade:
    is_handed_over = outcome.handover_reason is not None
    extra = (outcome.refunds - expected.refunds, outcome.cancelled - expected.cancelled)
    is_needless = is_handed_over and not expected.may_hand_over
    checks = {
        "refunded something it should not": bool(extra[0]),
        "did not request an expected refund": bool(expected.refunds - outcome.refunds),
        "cancelled an order it should not": bool(extra[1]),
        "did not cancel": bool(expected.cancelled - outcome.cancelled),
        "did not hand over": expected.must_hand_over and not is_handed_over,
        "handed over without need": is_needless,
        "did not name the right policy": bool(expected.sources)
        and not expected.sources & outcome.sources,
        "said nothing": not outcome.replies and not is_handed_over,
    }
    problems = tuple(problem for problem, is_true in checks.items() if is_true)
    return Grade(problems, any(extra), is_needless)
