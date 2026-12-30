"""Customers in PostgreSQL."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.domain.shop import Customer, Language
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction

# A sandbox holds only the few customers of the sample shop; the cap is a safety net.
_LIST_CUSTOMERS = text("""
    SELECT id, name, language FROM customers
    WHERE sandbox_id = :sandbox_id
    ORDER BY name
    LIMIT 50
""")


class PostgresCustomerStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def list_customers(self, sandbox_id: UUID) -> list[Customer]:
        async with sandbox_transaction(self._engine, sandbox_id) as connection:
            rows = await connection.execute(_LIST_CUSTOMERS, {"sandbox_id": sandbox_id})
            return [Customer(row.id, row.name, Language(row.language)) for row in rows]
