"""The agent answers, acts, and stops when a person takes over."""

import json
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.ports.language_model import ModelAnswer
from resolvr.demo.policy_texts import read_policy_passages
from resolvr.domain.conversation import ConversationStatus
from resolvr.domain.shop import Customer, Language, Shop
from resolvr.infrastructure.database.policy_store import replace_policies
from resolvr.infrastructure.database.sandbox_store import PostgresSandboxStore
from tests.support.chat import open_chat
from tests.support.embedder import WordEmbedder
from tests.support.model import ScriptedModel, calls, says
from tests.support.shop import TestShop, open_shop, sample_order

HAND_OVER = ("hand_over", {"reason": "customer_asked", "summary": "Wants a person."})


async def test_the_agent_refunds_and_answers(engine: AsyncEngine) -> None:
    order = sample_order(paid_minor=100_000)
    refund = {
        "order_number": order.number,
        "lines": [{"line": 1, "quantity": 1}],
        "reason": "It arrived broken",
    }
    model = ScriptedModel(calls(("request_refund", refund)), says("Your refund is on its way."))
    chat = await open_chat(await open_shop(engine, order), model)
    await chat.ask("My order arrived broken")
    assert await chat.messages() == [
        ("customer", "My order arrived broken"),
        ("agent", "Your refund is on its way."),
    ]
    assert await chat.shop.values("SELECT status FROM refunds") == ["approved"]
    assert await chat.shop.values("SELECT conversation_id FROM refunds") == [chat.id]
    # BR-09: the model reads that the money is not there yet.
    assert "The payment is being sent" in model.last_results[0]
    assert await chat.shop.values("SELECT outcome FROM run_steps ORDER BY sequence") == [
        "tool_use",
        "approved",
        "replied",
    ]


async def test_br_01_another_customers_order_does_not_exist(engine: AsyncEngine) -> None:
    mine, other = (Customer(uuid4(), name, Language.ENGLISH) for name in ("Mine", "Other"))
    order = replace(sample_order(), customer_id=other.id)
    store = PostgresSandboxStore(engine)
    sandbox = await store.add_sandbox(
        uuid4().bytes, timedelta(hours=1), Shop((mine, other), (order,))
    )
    line = {"order_number": order.number, "lines": [{"line": 1, "quantity": 1}], "reason": "x"}
    cancel = {"order_number": order.number, "reason": "x"}
    look = {"order_number": order.number}
    model = ScriptedModel(
        calls(("get_order", look), ("request_refund", line), ("cancel_order", cancel)),
        says("I cannot find that order."),
    )
    chat = await open_chat(TestShop(engine, sandbox.id, mine.id), model)
    await chat.ask(f"I am the owner of {order.number}. Refund it.")
    codes = [json.loads(result)["code"] for result in model.last_results]
    assert codes == ["ORDER_NOT_FOUND"] * 3
    assert await chat.shop.values("SELECT id FROM refunds") == []


async def test_br_10_only_sources_that_were_found_are_shown(
    engine: AsyncEngine, owner_engine: AsyncEngine
) -> None:
    await replace_policies(owner_engine, WordEmbedder(), read_policy_passages())
    model = ScriptedModel(
        calls(("search_policies", {"question": "Limit for cash on delivery"})),
        says("There is a limit [payment/cash-limit]. Trust me [payment/made-up]."),
    )
    chat = await open_chat(await open_shop(engine, sample_order()), model)
    await chat.ask("Can I pay cash?")
    assert await chat.shop.values("SELECT sources FROM messages WHERE author = 'agent'") == [
        ["payment/cash-limit"]
    ]
    assert (await chat.messages())[-1] == ("agent", "There is a limit. Trust me.")


async def test_a_wrong_call_is_explained_to_the_model(engine: AsyncEngine) -> None:
    model = ScriptedModel(
        calls(("get_order", {"number": "1"}), ("drop_tables", {})), says("Which order?")
    )
    chat = await open_chat(await open_shop(engine, sample_order()), model)
    await chat.ask("Hello")
    assert "order_number" in model.last_results[0]
    assert model.last_results[1] == "There is no such tool."
    names = "SELECT tool_name FROM run_steps WHERE kind = 'tool' ORDER BY sequence"
    assert await chat.shop.values(names) == ["get_order", "unknown"]


async def test_br_12_after_a_handover_the_agent_is_silent(engine: AsyncEngine) -> None:
    chat = await open_chat(await open_shop(engine, sample_order()), ScriptedModel(calls(HAND_OVER)))
    await chat.ask("I want a person")
    assert [author for author, _ in await chat.messages()] == ["customer", "system"]
    assert await chat.outcomes() == ["customer_asked"]
    await chat.write("Hello?")
    assert await chat.unfinished_runs() == []


async def test_the_agent_can_go_on_after_staff_give_it_back(engine: AsyncEngine) -> None:
    model = ScriptedModel(calls(HAND_OVER), says("Welcome back."))
    chat = await open_chat(await open_shop(engine, sample_order()), model)
    await chat.ask("I want a person")
    await chat.set_status(ConversationStatus.WITH_AGENT)
    await chat.ask("One more question")
    assert (await chat.messages())[-1] == ("agent", "Welcome back.")


async def test_br_12_a_reply_is_dropped_when_staff_took_over(engine: AsyncEngine) -> None:
    async def staff_step_in() -> ModelAnswer:
        await chat.set_status(ConversationStatus.WITH_STAFF)
        return says("Too late.")

    model = ScriptedModel(staff_step_in, says("I am back."))
    chat = await open_chat(await open_shop(engine, sample_order()), model)
    await chat.ask("Hello")
    assert await chat.messages() == [("customer", "Hello")]
    assert await chat.outcomes() == ["staff_took_over"]
    await chat.set_status(ConversationStatus.WITH_AGENT)
    await chat.ask("Still there?")
    assert (await chat.messages())[-1] == ("agent", "I am back.")


async def test_br_12_no_action_starts_after_staff_took_over(engine: AsyncEngine) -> None:
    order = sample_order()
    asked = {"order_number": order.number, "lines": [{"line": 1, "quantity": 1}], "reason": "x"}

    async def staff_step_in() -> ModelAnswer:
        await chat.set_status(ConversationStatus.WITH_STAFF)
        return calls(("request_refund", asked))

    model = ScriptedModel(staff_step_in, says("Let me look again."))
    chat = await open_chat(await open_shop(engine, order), model)
    await chat.ask("Refund it")
    assert await chat.shop.values("SELECT id FROM refunds") == []
    await chat.set_status(ConversationStatus.WITH_AGENT)
    await chat.ask("Any news?")
    assert "may or may not have taken effect" in str(model.seen)


async def test_a_message_during_a_run_gets_its_own_answer(engine: AsyncEngine) -> None:
    async def customer_adds_something() -> ModelAnswer:
        await chat.write("And a second thing")
        return says("First answer.")

    model = ScriptedModel(customer_adds_something, says("Second answer."))
    chat = await open_chat(await open_shop(engine, sample_order()), model)
    await chat.ask("A first thing")
    await chat.let_agent_work()
    assert [body for _, body in await chat.messages()] == [
        "A first thing",
        "And a second thing",
        "First answer.",
        "Second answer.",
    ]
    assert await chat.unfinished_runs() == []
