"""BR-15: no sandbox can read or change another sandbox's records."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.sandbox_session import open_sandbox
from resolvr.infrastructure.database.sandbox_store import PostgresSandboxStore
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction

TENANT_TABLES = ("customers", "orders", "order_lines")
# Tables that hold no tenant's records.
SHARED_TABLES = {
    "alembic_version",
    "daily_spend",
    "fake_provider_payments",
    "policy_passages",
    "sandboxes",
}

INSERT_CUSTOMER = text(
    "INSERT INTO customers (id, sandbox_id, name, language) VALUES (:id, :sandbox_id, 'X', 'en')"
)
INSERT_ORDER = text("""
    INSERT INTO orders
        (id, sandbox_id, customer_id, number, status, currency, paid_minor, placed_at)
    VALUES (:id, :sandbox_id, :customer_id, 'R-1', 'placed', 'BDT', 0, now())
""")


@pytest.fixture
async def two_sandboxes(engine: AsyncEngine) -> tuple[UUID, UUID]:
    store = PostgresSandboxStore(engine)
    first, second = await open_sandbox(store), await open_sandbox(store)
    return first.sandbox.id, second.sandbox.id


@pytest.mark.parametrize("table", TENANT_TABLES)
async def test_br_15_a_query_without_its_filter_returns_only_own_records(
    engine: AsyncEngine, two_sandboxes: tuple[UUID, UUID], table: str
) -> None:
    for sandbox_id in two_sandboxes:
        async with sandbox_transaction(engine, sandbox_id) as connection:
            seen = await connection.scalars(text(f"SELECT sandbox_id FROM {table}"))  # noqa: S608 - fixed names
            assert set(seen) == {sandbox_id}


@pytest.mark.parametrize("table", TENANT_TABLES)
@pytest.mark.usefixtures("two_sandboxes")
async def test_br_15_without_a_chosen_sandbox_nothing_is_visible(
    engine: AsyncEngine, table: str
) -> None:
    async with engine.connect() as connection:
        count = await connection.scalar(text(f"SELECT count(*) FROM {table}"))  # noqa: S608 - fixed names
    assert count == 0


async def test_br_15_the_chosen_sandbox_does_not_stay_on_the_connection(
    engine: AsyncEngine, two_sandboxes: tuple[UUID, UUID]
) -> None:
    async with sandbox_transaction(engine, two_sandboxes[0]) as connection:
        used = await connection.scalar(text("SELECT pg_backend_pid()"))
    async with engine.connect() as connection:
        assert await connection.scalar(text("SELECT pg_backend_pid()")) == used
        assert await connection.scalar(text("SELECT count(*) FROM customers")) == 0


async def test_br_15_a_record_cannot_be_written_into_another_sandbox(
    engine: AsyncEngine, two_sandboxes: tuple[UUID, UUID]
) -> None:
    own, other = two_sandboxes
    with pytest.raises(ProgrammingError, match="row-level security"):
        async with sandbox_transaction(engine, own) as connection:
            await connection.execute(INSERT_CUSTOMER, {"id": uuid4(), "sandbox_id": other})


async def test_br_15_an_order_cannot_point_to_another_sandbox_s_customer(
    engine: AsyncEngine, two_sandboxes: tuple[UUID, UUID]
) -> None:
    own, other = two_sandboxes
    async with sandbox_transaction(engine, other) as connection:
        customer_id = await connection.scalar(text("SELECT id FROM customers LIMIT 1"))
    values = {"id": uuid4(), "sandbox_id": own, "customer_id": customer_id}
    with pytest.raises(IntegrityError, match="foreign key"):
        async with sandbox_transaction(engine, own) as connection:
            await connection.execute(INSERT_ORDER, values)


@pytest.mark.parametrize("change", ["UPDATE customers SET name = 'X'", "DELETE FROM customers"])
async def test_br_15_the_app_has_no_right_to_change_customers(
    engine: AsyncEngine, two_sandboxes: tuple[UUID, UUID], change: str
) -> None:
    with pytest.raises(DBAPIError, match="permission denied"):
        async with sandbox_transaction(engine, two_sandboxes[0]) as connection:
            await connection.execute(text(change))


async def test_br_15_every_table_is_protected(owner_engine: AsyncEngine) -> None:
    """Fails when a later migration adds a table and forgets its protection."""
    query = text("""
        SELECT c.relname FROM pg_class c
        WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p')
          AND NOT (
            c.relrowsecurity
            AND EXISTS (SELECT FROM pg_policy p WHERE p.polrelid = c.oid)
            AND EXISTS (SELECT FROM pg_attribute a WHERE a.attrelid = c.oid
                        AND a.attname = 'sandbox_id' AND a.attnotnull)
          )
    """)
    async with owner_engine.connect() as connection:
        unprotected = set(await connection.scalars(query))
    assert unprotected == SHARED_TABLES
