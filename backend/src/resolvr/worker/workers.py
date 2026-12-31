"""Starts the background workers beside the API, in the same process."""

import asyncio
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from typing import Final
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.agent.run_loop import AgentRunner
from resolvr.application.ports.payment_provider import PaymentProvider
from resolvr.application.ports.unit_of_work import OpenUnitOfWork
from resolvr.application.record_refund import SEND_REFUND_JOB
from resolvr.application.send_message import RUN_AGENT_JOB
from resolvr.application.send_refund import send_refund
from resolvr.infrastructure.database.job_queue import Job, JobQueue
from resolvr.worker.cleanup_loop import keep_cleaning
from resolvr.worker.job_loop import JobHandler, run_jobs

WORKER_COUNT: Final = 4
RUN_MAX_ATTEMPTS: Final = 3


def job_handlers(
    open_work: OpenUnitOfWork, provider: PaymentProvider, runner: AgentRunner
) -> Mapping[str, JobHandler]:
    async def handle_send_refund(job: Job) -> bool:
        refund_id = UUID(job.payload["refund_id"])
        return await send_refund(open_work, provider, job.sandbox_id, refund_id)

    async def handle_run_agent(job: Job) -> bool:
        run_id = UUID(job.payload["run_id"])
        # A customer must not wait forever for a run that fails each time.
        if job.attempts > RUN_MAX_ATTEMPTS:
            await runner.give_up(job.sandbox_id, run_id)
        else:
            await runner.run(job.sandbox_id, run_id)
        return True

    return {SEND_REFUND_JOB: handle_send_refund, RUN_AGENT_JOB: handle_run_agent}


@asynccontextmanager
async def running_workers(
    engine: AsyncEngine, handlers: Mapping[str, JobHandler]
) -> AsyncGenerator[None]:
    queue = JobQueue(engine)
    workers = [asyncio.create_task(run_jobs(queue, handlers)) for _ in range(WORKER_COUNT)]
    workers.append(asyncio.create_task(keep_cleaning(engine)))
    try:
        yield
    finally:
        # An interrupted job is safe: its lease runs out and it is done again.
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
