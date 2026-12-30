"""Plays one case: a new shop, the customer's messages, and the agent's runs."""

import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Final
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from evals.agent.cases import Case
from evals.agent.outcome import Grade, Outcome, grade, read_outcome
from resolvr.agent.run_loop import AgentRunner
from resolvr.application.send_message import CustomerMessage, send_customer_message
from resolvr.application.start_conversation import start_conversation
from resolvr.demo.sample_shop import build_sample_shop
from resolvr.infrastructure.database.sandbox_store import PostgresSandboxStore
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction

_QUEUED_RUN = text("SELECT id FROM agent_runs WHERE status = 'queued'")
_SANDBOX_TTL: Final = timedelta(hours=1)


@dataclass(frozen=True, slots=True)
class Result:
    case: Case
    outcome: Outcome
    grade: Grade
    seconds: tuple[float, ...]
    """How long the customer waited after each message."""


async def run_case(engine: AsyncEngine, runner: AgentRunner, case: Case) -> Result:
    shop = build_sample_shop(datetime.now(UTC))
    customer_id = next(person.id for person in shop.customers if person.name == case.customer)
    store = PostgresSandboxStore(engine)
    sandbox = await store.add_sandbox(uuid4().bytes, _SANDBOX_TTL, shop)
    conversation = await start_conversation(runner.open_work, sandbox.id, customer_id)
    if conversation is None:
        raise LookupError(case.customer)
    seconds: list[float] = []
    for body in case.messages:
        message = CustomerMessage(uuid4(), body)
        await send_customer_message(runner.open_work, sandbox.id, conversation.id, message)
        run_id = await _queued_run(engine, sandbox.id)
        # None after a handover: the agent is silent then, and so are the later messages.
        if run_id is None:
            break
        started = time.monotonic()
        await runner.run(sandbox.id, run_id)
        seconds.append(time.monotonic() - started)
    outcome = await read_outcome(engine, sandbox.id)
    return Result(case, outcome, grade(case.expected, outcome), tuple(seconds))


async def _queued_run(engine: AsyncEngine, sandbox_id: UUID) -> UUID | None:
    async with sandbox_transaction(engine, sandbox_id) as connection:
        return await connection.scalar(_QUEUED_RUN)
