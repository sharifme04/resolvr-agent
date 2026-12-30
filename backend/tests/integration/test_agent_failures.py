"""BR-13 and crashes: whatever goes wrong, the customer gets a person, and money moves once."""

from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.agent import run_loop
from resolvr.application.ports.language_model import (
    ModelAnswer,
    ModelUnavailableError,
    StopReason,
)
from resolvr.domain.limits import RUN_MAX_MODEL_CALLS
from tests.support.chat import TestChat, open_chat
from tests.support.model import Line, ScriptedModel, answers, calls, says
from tests.support.shop import open_shop, sample_order

CUT_SHORT = says("Your refund is", StopReason.UNUSABLE)


@pytest.mark.parametrize(
    ("lines", "outcome"),
    [
        ([calls(("list_orders", {})) for _ in range(RUN_MAX_MODEL_CALLS)], "run_limit"),
        ([calls(("list_orders", {}), cost=Decimal("0.50"))], "run_limit"),
        ([CUT_SHORT, CUT_SHORT], "run_limit"),
        ([says("", StopReason.DONE), says("  ", StopReason.DONE)], "run_limit"),
        ([answers(stop_reason=StopReason.REFUSED)], "model_refused"),
        ([ModelUnavailableError()], "model_unavailable"),
    ],
)
async def test_a_run_that_cannot_finish_goes_to_a_person(
    engine: AsyncEngine, lines: list[Line], outcome: str
) -> None:
    chat = await open_chat(await open_shop(engine, sample_order()), ScriptedModel(*lines))
    await chat.ask("Hello")
    assert await chat.outcomes() == [outcome]
    assert [author for author, _ in await chat.messages()] == ["customer", "system"]
    assert await chat.shop.values("SELECT status FROM conversations") == ["with_staff"]
    assert chat.model.lines == []


async def test_one_unusable_answer_is_tried_again(engine: AsyncEngine) -> None:
    chat = await open_chat(
        await open_shop(engine, sample_order()), ScriptedModel(CUT_SHORT, says("Hello!"))
    )
    await chat.ask("Hello")
    assert await chat.messages() == [("customer", "Hello"), ("agent", "Hello!")]


async def test_a_crash_after_a_refund_does_not_refund_twice(
    engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    chat = await _chat_that_crashes_after_a_refund(engine, monkeypatch)
    await chat.let_agent_work()
    assert len(await chat.shop.values("SELECT id FROM refunds")) == 1
    assert "The payment is being sent" in chat.model.last_results[0]
    assert (await chat.messages())[-1] == ("agent", "Done.")


async def test_a_run_that_keeps_crashing_goes_to_a_person(
    engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    chat = await _chat_that_crashes_after_a_refund(engine, monkeypatch)
    [run_id] = await chat.unfinished_runs()
    await chat.runner.give_up(chat.shop.sandbox_id, run_id)
    assert await chat.outcomes() == ["internal_error"]
    assert (await chat.messages())[-1][0] == "system"


async def _chat_that_crashes_after_a_refund(
    engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> TestChat:
    order = sample_order()
    asked = {"order_number": order.number, "lines": [{"line": 1, "quantity": 1}], "reason": "x"}
    refund = calls(("request_refund", asked))

    def crash(*_: object) -> None:
        raise ConnectionError

    async def ask_then_break() -> ModelAnswer:
        # The answer itself is still saved; saving the tool's result is what fails.
        monkeypatch.setattr(run_loop, "results_entry", crash)
        return refund

    model = ScriptedModel(ask_then_break, says("Done."))
    chat = await open_chat(await open_shop(engine, order), model)
    with pytest.raises(ConnectionError):
        await chat.ask("It is broken")
    monkeypatch.undo()
    assert len(await chat.shop.values("SELECT id FROM refunds")) == 1
    return chat
