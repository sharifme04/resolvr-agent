"""A transaction that can see one sandbox only (BR-15)."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

# `true` ends the setting with the transaction, so a pooled connection never carries
# one visitor's sandbox into the next visitor's work.
_CHOOSE_SANDBOX = text("SELECT set_config('resolvr.sandbox_id', :sandbox_id, true)")


@asynccontextmanager
async def sandbox_transaction(
    engine: AsyncEngine, sandbox_id: UUID
) -> AsyncGenerator[AsyncConnection]:
    async with engine.begin() as connection:
        await connection.execute(_CHOOSE_SANDBOX, {"sandbox_id": str(sandbox_id)})
        yield connection
