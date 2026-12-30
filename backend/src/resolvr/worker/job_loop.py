"""Takes background jobs and runs them until the process stops."""

import asyncio
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Final

from resolvr.infrastructure.database.job_queue import Job, JobQueue

logger = logging.getLogger(__name__)

LEASE: Final = timedelta(seconds=60)
IDLE_SECONDS: Final = 0.5
FIRST_RETRY: Final = timedelta(seconds=2)
LONGEST_RETRY: Final = timedelta(minutes=5)

type JobHandler = Callable[[Job], Awaitable[bool]]
"""Does the job and tells whether it is finished. `False` means: try again later."""


async def run_jobs(queue: JobQueue, handlers: Mapping[str, JobHandler]) -> None:
    while True:
        try:
            is_idle = not await run_next_job(queue, handlers)
        except Exception as error:  # noqa: BLE001 - the outermost loop must survive any failure
            logger.error("job_loop_failed type=%s", type(error).__name__)
            is_idle = True
        if is_idle:
            await asyncio.sleep(IDLE_SECONDS)


async def run_next_job(queue: JobQueue, handlers: Mapping[str, JobHandler]) -> bool:
    """Runs one due job. Tells whether there was one."""
    job = await queue.claim(LEASE)
    if job is None:
        return False
    async with _lease_kept(queue, job):
        is_finished = await _is_finished(job, handlers)
    if is_finished:
        await queue.finish(job)
    else:
        await queue.postpone(job, retry_delay(job.attempts))
    return True


@asynccontextmanager
async def _lease_kept(queue: JobQueue, job: Job) -> AsyncGenerator[None]:
    """Renews the lease while the job runs, so that no other worker takes a slow job."""

    async def renew() -> None:
        while True:
            await asyncio.sleep(LEASE.total_seconds() / 3)
            await queue.postpone(job, LEASE)

    renewal = asyncio.create_task(renew())
    try:
        yield
    finally:
        renewal.cancel()
        await asyncio.gather(renewal, return_exceptions=True)


def retry_delay(attempts: int) -> timedelta:
    # The exponent is capped so that a very old job cannot overflow the interval.
    return min(FIRST_RETRY * 2 ** min(attempts - 1, 10), LONGEST_RETRY)


async def _is_finished(job: Job, handlers: Mapping[str, JobHandler]) -> bool:
    try:
        return await handlers[job.kind](job)
    except Exception as error:  # noqa: BLE001 - one broken job must not stop the others
        logger.error(
            "job_failed id=%s kind=%s attempt=%s type=%s",
            job.id,
            job.kind,
            job.attempts,
            type(error).__name__,
        )
        return False
