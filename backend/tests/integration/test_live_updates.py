"""Open browser tabs hear what happens, in order, and only about their conversation."""

import asyncio
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.api.live_stream import event_stream
from resolvr.infrastructure.live_updates import LiveUpdateHub
from tests.support.chat import TestChat, agent_runner, open_chat
from tests.support.model import ScriptedModel, calls, says
from tests.support.shop import open_shop, sample_order


async def test_a_tab_follows_a_run(engine: AsyncEngine) -> None:
    model = ScriptedModel(calls(("list_orders", {})), says("Line one\nline two"))
    chat = await open_chat(await open_shop(engine, sample_order()), model)
    hub = LiveUpdateHub()
    chat = TestChat(chat.shop, chat.id, model, agent_runner(engine, model, hub))
    with hub.listen(chat.id) as updates, hub.listen(uuid4()) as other_tab:
        await chat.ask("Hello")
        heard = [updates.get_nowait() for _ in range(updates.qsize())]
        assert other_tab.empty()
    assert [(update.kind, update.value) for update in heard] == [
        ("changed", ""),  # the customer's message
        ("changed", ""),  # the run began
        ("thinking", ""),
        ("tool", "list_orders"),
        ("thinking", ""),
        ("text", "Line one\nline two"),
        ("changed", ""),  # the reply is stored
    ]


async def test_the_stream_is_valid_and_lets_go_of_closed_tabs() -> None:
    hub, conversation_id = LiveUpdateHub(), uuid4()
    stream = event_stream(hub, conversation_id)
    assert await anext(stream) == 'event: changed\ndata: ""\n\n'
    await hub.text_written(conversation_id, "one\ntwo")
    async with asyncio.timeout(1):
        assert await anext(stream) == 'event: text\ndata: "one\\ntwo"\n\n'
    await stream.aclose()
    assert not hub.has_listeners(conversation_id)
