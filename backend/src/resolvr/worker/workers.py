"""Starts the background workers beside the API, in the same process."""

import asyncio
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from typing import Final
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.ports.payment_provider import PaymentProvider
from resolvr.application.record_refund import SEND_REFUND_JOB
from resolvr.application.send_refund import send_refund
from resolvr.infrastructure.database.job_queue import Job, JobQueue
from resolvr.infrastructure.database.unit_of_work import unit_of_work_opener
from resolvr.worker.job_loop import JobHandler, run_jobs

WORKER_COUNT: Final = 4


def job_handlers(engine: AsyncEngine, provider: PaymentProvider) -> Mapping[str, JobHandler]:
    open_work = unit_of_work_opener(engine)

    async def handle_send_refund(job: Job) -> bool:
        refund_id = UUID(job.payload["refund_id"])
        return await send_refund(open_work, provider, job.sandbox_id, refund_id)

    return {SEND_REFUND_JOB: handle_send_refund}


@asynccontextmanager
async def running_workers(
    engine: AsyncEngine, handlers: Mapping[str, JobHandler]
) -> AsyncGenerator[None]:
    queue = JobQueue(engine)
    workers = [asyncio.create_task(run_jobs(queue, handlers)) for _ in range(WORKER_COUNT)]
    try:
        yield
    finally:
        # An interrupted job is safe: its lease runs out and it is done again.
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
