"""Background jobs: claimed once, retried after a failure or a crash."""

import asyncio
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.infrastructure.database.job_queue import Job, JobQueue
from resolvr.infrastructure.payments.fake_provider import FakePaymentProvider
from resolvr.worker.job_loop import LONGEST_RETRY, retry_delay, run_next_job
from resolvr.worker.workers import job_handlers, running_workers
from tests.support.shop import TestShop, accepted, open_shop, sample_order

LEASE = timedelta(seconds=30)


@pytest.fixture
async def shop(engine: AsyncEngine, owner_engine: AsyncEngine) -> TestShop:
    """A shop whose refund job is the only one in the database."""
    async with owner_engine.begin() as connection:
        await connection.execute(text("DELETE FROM outbox_jobs"))
    order = sample_order()
    shop = await open_shop(engine, order)
    accepted(await shop.refund(order))
    return shop


async def test_many_workers_claim_a_job_once(engine: AsyncEngine, shop: TestShop) -> None:
    queue = JobQueue(engine)
    claimed = [job for job in await asyncio.gather(*(queue.claim(LEASE) for _ in range(8))) if job]
    assert [job.sandbox_id for job in claimed] == [shop.sandbox_id]


async def test_a_job_comes_back_when_its_worker_died(engine: AsyncEngine, shop: TestShop) -> None:
    queue = JobQueue(engine)
    first = await queue.claim(timedelta(0))
    second = await queue.claim(LEASE)
    assert first is not None
    assert second is not None
    assert (second.id, second.attempts) == (first.id, 2)
    assert second.sandbox_id == shop.sandbox_id


async def test_a_failing_job_is_postponed_not_lost(engine: AsyncEngine, shop: TestShop) -> None:
    async def fail(job: Job) -> bool:
        raise RuntimeError(job.kind)

    queue = JobQueue(engine)
    assert await run_next_job(queue, {"send_refund": fail})
    assert not await run_next_job(queue, {"send_refund": fail})
    later = "SELECT finished_at IS NULL AND run_after > now() FROM outbox_jobs"
    assert await shop.values(later) == [True]


async def test_the_running_workers_pay_a_refund(engine: AsyncEngine, shop: TestShop) -> None:
    async with running_workers(engine, job_handlers(engine, FakePaymentProvider(engine))):
        async with asyncio.timeout(5):
            # Polling on purpose: the test watches the database as another process would.
            while await shop.values("SELECT status FROM refunds") != ["paid"]:  # noqa: ASYNC110
                await asyncio.sleep(0.05)


def test_retries_slow_down_up_to_a_limit() -> None:
    assert [retry_delay(attempt).seconds for attempt in (1, 2, 3)] == [2, 4, 8]
    assert retry_delay(10_000) == LONGEST_RETRY
