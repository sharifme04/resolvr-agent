"""Sandboxes in PostgreSQL."""

from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.domain.sandbox import Sandbox
from resolvr.domain.shop import Shop
from resolvr.infrastructure.database.sandbox_transaction import sandbox_transaction
from resolvr.infrastructure.database.shop_writer import insert_shop

_INSERT_SANDBOX = text("""
    INSERT INTO sandboxes (id, expires_at, session_token_hash)
    VALUES (:id, now() + :lifetime, :token_hash)
    RETURNING expires_at
""")

_FIND_ACTIVE = text("""
    SELECT id, expires_at FROM sandboxes
    WHERE session_token_hash = :token_hash AND expires_at > now()
""")


class PostgresSandboxStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def add_sandbox(self, token_hash: bytes, lifetime: timedelta, shop: Shop) -> Sandbox:
        sandbox_id = uuid4()
        values = {"id": sandbox_id, "lifetime": lifetime, "token_hash": token_hash}
        async with sandbox_transaction(self._engine, sandbox_id) as connection:
            expires_at = (await connection.execute(_INSERT_SANDBOX, values)).scalar_one()
            await insert_shop(connection, sandbox_id, shop)
        return Sandbox(sandbox_id, expires_at)

    async def find_active_sandbox(self, token_hash: bytes) -> Sandbox | None:
        async with self._engine.connect() as connection:
            found = await connection.execute(_FIND_ACTIVE, {"token_hash": token_hash})
            row = found.one_or_none()
        return Sandbox(row.id, row.expires_at) if row else None
