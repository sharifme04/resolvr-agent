"""Staff and the agent share a conversation, but never answer side by side (BR-12)."""

from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.ports.unit_of_work import Actor, ActorKind
from resolvr.application.staff_conversation import (
    StaffMessage,
    StaffProblem,
    change_conversation_status,
    send_staff_message,
)
from resolvr.domain.conversation import ConversationStatus
from resolvr.infrastructure.database.staff_reader import PostgresStaffReader
from tests.support.chat import TestChat, open_chat
from tests.support.model import ScriptedModel, calls, says
from tests.support.shop import open_shop, sample_order

STAFF = Actor(ActorKind.STAFF, "demo_staff")
WITH_AGENT, WITH_STAFF, CLOSED = ConversationStatus


async def _open(engine: AsyncEngine, *lines: str) -> TestChat:
    model = ScriptedModel(*(says(line) for line in lines))
    return await open_chat(await open_shop(engine, sample_order()), model)


async def _set(chat: TestChat, status: ConversationStatus) -> StaffProblem | None:
    address = (chat.shop.sandbox_id, chat.id)
    return await change_conversation_status(chat.runner.open_work, address, status, STAFF)


async def _reply(chat: TestChat, body: str) -> StaffProblem | None:
    message = StaffMessage(uuid4(), body, STAFF)
    return await send_staff_message(chat.runner.open_work, chat.shop.sandbox_id, chat.id, message)


async def test_staff_must_take_over_before_they_answer(engine: AsyncEngine) -> None:
    chat = await _open(engine)
    assert await _reply(chat, "Hi") is StaffProblem.CONVERSATION_NOT_WITH_STAFF
    assert await _set(chat, WITH_STAFF) is None
    assert await _reply(chat, "Hi") is None
    assert [author for author, _ in await chat.messages()] == ["system", "staff"]


async def test_the_agent_reads_what_staff_wrote(engine: AsyncEngine) -> None:
    chat = await _open(engine, "As my colleague said.")
    await _set(chat, WITH_STAFF)
    await chat.write("Can you change my address?")
    await _reply(chat, "I changed it to Road 5.")
    await _set(chat, WITH_AGENT)
    # The customer already has an answer, so the agent waits.
    assert await chat.unfinished_runs() == []
    await chat.ask("What is my address now?")
    assert "A member of staff wrote: I changed it to Road 5." in str(chat.model.seen[-1].content)


async def test_an_unanswered_customer_is_answered_when_given_back(engine: AsyncEngine) -> None:
    chat = await _open(engine, "Here I am.")
    await _set(chat, WITH_STAFF)
    await chat.write("Is anybody there?")
    await _set(chat, WITH_AGENT)
    await chat.let_agent_work()
    assert (await chat.messages())[-1] == ("agent", "Here I am.")


@pytest.mark.parametrize("wanted", list(ConversationStatus))
async def test_a_closed_conversation_stays_closed(
    engine: AsyncEngine, wanted: ConversationStatus
) -> None:
    chat = await _open(engine)
    assert await _set(chat, CLOSED) is None
    assert await _set(chat, wanted) is StaffProblem.STATUS_CHANGE_NOT_POSSIBLE
    assert await chat.write("Hello?") == "CONVERSATION_CLOSED"


async def test_a_refund_that_staff_decide_is_not_the_agents_alone(engine: AsyncEngine) -> None:
    order = sample_order(paid_minor=890_000)
    lines = [{"line": 1, "quantity": 1}]
    asked = {"order_number": order.number, "lines": lines, "reason": "It is broken"}
    model = ScriptedModel(calls(("request_refund", asked)), says("A colleague will check."))
    chat = await open_chat(await open_shop(engine, order), model)
    await chat.ask("It is broken")
    metrics = await PostgresStaffReader(engine).metrics(chat.shop.sandbox_id)
    assert (metrics.conversations, metrics.resolved_by_agent, metrics.handed_over) == (1, 0, 0)


async def test_the_inbox_runs_and_numbers(engine: AsyncEngine) -> None:
    hand_over = ("hand_over", {"reason": "complaint", "summary": "The customer is angry."})
    model = ScriptedModel(says("Hello!"), calls(hand_over))
    chat = await open_chat(await open_shop(engine, sample_order()), model)
    reader, sandbox_id = PostgresStaffReader(engine), chat.shop.sandbox_id
    assert await reader.inbox(sandbox_id) == []
    await chat.ask("Hi")
    metrics = await reader.metrics(sandbox_id)
    assert (metrics.conversations, metrics.resolved_by_agent, metrics.handed_over) == (1, 1, 0)
    await chat.ask("This is terrible")
    metrics = await reader.metrics(sandbox_id)
    assert (metrics.conversations, metrics.resolved_by_agent, metrics.handed_over) == (1, 0, 1)
    assert str(metrics.cost_usd) == "0.020000"
    assert metrics.median_run_seconds is not None
    [entry] = await reader.inbox(sandbox_id)
    assert (entry.status, entry.handover_reason) == ("with_staff", "complaint")
    assert entry.handover_summary == "The customer is angry."
    newest, _ = await reader.runs(sandbox_id, chat.id)
    assert (newest.status, newest.outcome) == ("handed_over", "complaint")
    assert [step.tool_name for step in newest.steps] == [None, "hand_over"]
