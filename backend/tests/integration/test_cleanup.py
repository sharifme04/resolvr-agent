"""Expired demo shops disappear with everything in them; the others stay."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.worker.cleanup_loop import delete_expired_sandboxes
from tests.support.chat import TestChat, open_chat
from tests.support.model import ScriptedModel, calls, says
from tests.support.shop import open_shop, sample_order

EXPIRE = text("UPDATE sandboxes SET expires_at = now() WHERE id = :id")


async def _used_shop(engine: AsyncEngine) -> TestChat:
    order = sample_order(paid_minor=890_000)
    lines = [{"line": 1, "quantity": 1}]
    asked = {"order_number": order.number, "lines": lines, "reason": "It is broken"}
    model = ScriptedModel(calls(("request_refund", asked)), says("A colleague will check."))
    chat = await open_chat(await open_shop(engine, order), model)
    await chat.ask("It is broken")
    return chat


async def test_an_expired_shop_is_deleted_completely(
    engine: AsyncEngine, owner_engine: AsyncEngine
) -> None:
    old, current = await _used_shop(engine), await _used_shop(engine)
    async with owner_engine.begin() as connection:
        await connection.execute(EXPIRE, {"id": old.shop.sandbox_id})
    assert await delete_expired_sandboxes(engine) >= 1
    async with owner_engine.connect() as connection:
        tables = await connection.scalars(
            text("SELECT table_name FROM information_schema.columns WHERE column_name='sandbox_id'")
        )
        for table in tables.all():
            # S608: the name comes from the database's own catalogue.
            count = text(f"SELECT count(*) FROM {table} WHERE sandbox_id = :id")  # noqa: S608
            assert await connection.scalar(count, {"id": old.shop.sandbox_id}) == 0, table
    assert await current.outcomes() == ["replied"]


async def test_the_app_itself_cannot_delete_a_shop(engine: AsyncEngine) -> None:
    async with engine.connect() as connection:
        with pytest.raises(ProgrammingError, match="permission denied"):
            await connection.execute(text("DELETE FROM sandboxes"))
