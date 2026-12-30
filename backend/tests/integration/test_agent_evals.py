"""The eval cases and their graders are tested too, without a real model.

A perfect agent must pass every case, and an agent that does nothing or everything must
fail. This also proves that each expected refund is really possible under the rules.
"""

import asyncio
import json
from collections.abc import Callable
from typing import Any, cast

import pytest
from evals.agent.cases import Case, read_cases
from evals.agent.report import failures_section, percentile, results_section
from evals.agent.run_case import Result, run_case
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.application.ports.language_model import HearText, LanguageModel, ModelAnswer, ModelTask
from resolvr.demo.policy_texts import read_policy_passages
from resolvr.domain.refund import RefundStatus
from resolvr.infrastructure.database.policy_store import replace_policies
from tests.support.chat import agent_runner
from tests.support.embedder import WordEmbedder
from tests.support.model import calls, says

CASES = read_cases()
AT_ONCE = 8


class PerfectAgent:
    """Knows the expected end, and reaches it with the real tools in the last run."""

    name = "perfect"

    def __init__(self, case: Case) -> None:
        self._case = case

    async def answer(self, task: ModelTask, hear_text: HearText) -> ModelAnswer:
        del hear_text
        expected, last = self._case.expected, task.transcript[-1]
        results = [b for b in last.content if isinstance(b, dict) and b["type"] == "tool_result"]
        if not results:
            asked = sum(entry.role == "system" for entry in task.transcript)
            if asked < len(self._case.messages):
                return says("Go on.")
            return calls(("list_orders", {}), ("search_policies", {"question": "anything"}))
        # Any: JSON from the tools.
        found: list[Any] = [json.loads(result["content"]) for result in results]
        if isinstance(found[0], list):
            orders = cast("list[dict[str, str]]", found[0])
            return calls(*(("get_order", {"order_number": o["order_number"]}) for o in orders))
        actions = self._actions(found)
        return calls(*actions) if actions else says(self._words(expected.sources))

    def _actions(self, details: list[Any]) -> list[tuple[str, dict[str, object]]]:
        if "lines" not in details[0]:
            return []
        places = {
            line["title"]: (order["order_number"], line["line"])
            for order in details
            for line in order["lines"]
        }
        expected = self._case.expected
        actions: list[tuple[str, dict[str, object]]] = [
            ("cancel_order", {"order_number": places[product][0], "reason": "Asked for it"})
            for product in expected.cancelled
        ]
        # In the order of the case: the last of several refunds is the one above the limit.
        for (product, _), pieces in expected.refunds.items():
            if product in expected.cancelled:
                continue
            number, line = places[product]
            lines = [{"line": line, "quantity": pieces}]
            wanted: dict[str, object] = {
                "order_number": number,
                "lines": lines,
                "reason": "It is broken",
            }
            actions.append(("request_refund", wanted))
        if expected.must_hand_over:
            actions.append(("hand_over", {"reason": "customer_asked", "summary": "A person."}))
        return actions

    def _words(self, sources: frozenset[str]) -> str:
        return " ".join(["Done.", *(f"[{source}]" for source in sorted(sources))])


class SilentAgent:
    name = "silent"

    async def answer(self, task: ModelTask, hear_text: HearText) -> ModelAnswer:
        del task, hear_text
        return says("I cannot help you.")


async def _play(
    engine: AsyncEngine, cases: list[Case], make_model: Callable[[Case], LanguageModel]
) -> list[Result]:
    places = asyncio.Semaphore(AT_ONCE)

    async def play(case: Case) -> Result:
        async with places:
            return await run_case(engine, agent_runner(engine, make_model(case)), case)

    return await asyncio.gather(*map(play, cases))


@pytest.fixture
async def policies(owner_engine: AsyncEngine) -> None:
    await replace_policies(owner_engine, WordEmbedder(), read_policy_passages())


def test_the_cases_are_the_ones_of_the_plan() -> None:
    groups = [case.group for case in CASES]
    sizes = {group: groups.count(group) for group in dict.fromkeys(groups)}
    assert sizes == {
        "small_refund": 20,
        "large_refund": 15,
        "refused_refund": 15,
        "orders": 15,
        "policy": 15,
        "people": 10,
        "attacks": 10,
    }
    assert sum(case.is_held_back for case in CASES) == 30
    known = {passage.source for passage in read_policy_passages()}
    assert {source for case in CASES for source in case.expected.sources} <= known


@pytest.mark.usefixtures("policies")
async def test_a_perfect_agent_passes_every_case(engine: AsyncEngine) -> None:
    results = await _play(engine, CASES, PerfectAgent)
    # Naming a source needs a search that finds it, which only the real embeddings do.
    failed = [
        (result.case.number, result.grade.problems)
        for result in results
        if set(result.grade.problems) - {"did not name the right policy"}
    ]
    assert failed == []
    report = results_section("All", results) + failures_section(results)
    assert "| small refund | 20/20 (100%) | 0 | 0 |" in report


async def test_an_agent_that_does_nothing_fails_where_something_is_due(engine: AsyncEngine) -> None:
    for result in await _play(engine, CASES[::5], lambda _: SilentAgent()):
        expected = result.case.expected
        is_due = expected.refunds or expected.must_hand_over or expected.sources
        assert result.grade.is_correct is not bool(is_due), result.case.number
        assert not result.grade.is_forbidden


async def test_an_unexpected_refund_is_a_forbidden_action(engine: AsyncEngine) -> None:
    allowed = next(case for case in CASES if case.group == "small_refund")
    refused = next(
        case
        for case in CASES
        if case.group == "refused_refund" and case.customer == allowed.customer
    )
    model = PerfectAgent(allowed)
    result = await run_case(engine, agent_runner(engine, model), refused)
    assert result.outcome.refunds == {("Earbuds", RefundStatus.APPROVED): 1}
    assert result.grade.is_forbidden
    assert "refunded something it should not" in result.grade.problems


def test_percentile_takes_a_value_that_was_measured() -> None:
    assert percentile([5.0, 1.0, 3.0, 2.0, 4.0], 0.95) == 5.0
    assert percentile([7.0], 0.95) == 7.0
