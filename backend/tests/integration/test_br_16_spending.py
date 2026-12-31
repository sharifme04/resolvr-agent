"""BR-16: when today's budget is used up, the model is not called, and the customer is told."""

from collections.abc import AsyncGenerator
from dataclasses import replace
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from tests.support.chat import TestChat, open_chat
from tests.support.model import ScriptedModel, calls, says
from tests.support.shop import open_shop, sample_order

SPENT = text("SELECT coalesce(sum(cost_usd), 0) FROM daily_spend")


@pytest.fixture(autouse=True)
async def fresh_day(owner_engine: AsyncEngine) -> AsyncGenerator[None]:
    async with owner_engine.begin() as connection:
        await connection.execute(text("DELETE FROM daily_spend"))
    yield
    async with owner_engine.begin() as connection:
        await connection.execute(text("DELETE FROM daily_spend"))


async def _chat(engine: AsyncEngine, model: ScriptedModel, cap: str) -> TestChat:
    chat = await open_chat(await open_shop(engine, sample_order()), model)
    return replace(chat, runner=replace(chat.runner, daily_cap_usd=Decimal(cap)))


async def test_every_call_counts_for_everyone(engine: AsyncEngine) -> None:
    for _ in range(2):
        model = ScriptedModel(calls(("list_orders", {})), says("Hello!"))
        await (await _chat(engine, model, cap="1")).ask("Hi")
    async with engine.connect() as connection:
        assert await connection.scalar(SPENT) == Decimal("0.04")


async def test_a_used_up_budget_stops_the_model(engine: AsyncEngine) -> None:
    await (await _chat(engine, ScriptedModel(says("Hello!")), cap="0.01")).ask("Hi")
    # No line in the script: calling the model would fail the test.
    chat = await _chat(engine, ScriptedModel(), cap="0.01")
    await chat.ask("Hi")
    [_, (author, words)] = await chat.messages()
    assert author == "system"
    assert "budget for today" in str(words)
    assert await chat.outcomes() == ["daily_limit"]


async def test_yesterday_does_not_count(engine: AsyncEngine, owner_engine: AsyncEngine) -> None:
    async with owner_engine.begin() as connection:
        await connection.execute(text("INSERT INTO daily_spend VALUES (current_date - 1, 100)"))
    chat = await _chat(engine, ScriptedModel(says("Hello!")), cap="0.01")
    await chat.ask("Hi")
    assert (await chat.messages())[-1] == ("agent", "Hello!")
