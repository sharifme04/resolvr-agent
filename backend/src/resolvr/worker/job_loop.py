"""Takes background jobs and runs them until the process stops."""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Mapping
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
    if await _is_finished(job, handlers):
        await queue.finish(job)
    else:
        await queue.postpone(job, retry_delay(job.attempts))
    return True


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
