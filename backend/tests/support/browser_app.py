"""The real app for browser tests, with a predictable model in place of Claude.

Started by web/playwright.config.ts. Everything except the model and the embeddings is
the code that also runs in production.
"""

import asyncio
import json
from collections.abc import Mapping
from typing import Any, cast

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.api.app import create_app
from resolvr.application.ports.language_model import HearText, ModelAnswer, ModelTask
from resolvr.infrastructure.live_updates import LiveUpdateHub
from resolvr.infrastructure.payments.fake_provider import FakePaymentProvider
from resolvr.settings import Settings
from resolvr.worker.job_loop import JobHandler
from resolvr.worker.workers import job_handlers
from tests.support.chat import agent_runner
from tests.support.model import calls, says

WORD_SECONDS = 0.03


class KeywordModel:
    """Asks for a refund of the watch, calls a person, or repeats the question."""

    name = "keyword-model"

    async def answer(self, task: ModelTask, hear_text: HearText) -> ModelAnswer:
        last = next(entry for entry in reversed(task.transcript) if entry.role == "user")
        [block, *_] = last.content
        assert isinstance(block, dict)
        if block["type"] == "tool_result":
            return await self._after_tool(json.loads(block["content"]), hear_text)
        question = block["text"]
        if "watch" in question:
            return calls(("list_orders", {}))
        if "person" in question:
            summary = "The customer asked for a person."
            return calls(("hand_over", {"reason": "customer_asked", "summary": summary}))
        return await self._say(f"You asked: {question}", hear_text)

    async def _after_tool(self, result: object, hear_text: HearText) -> ModelAnswer:
        if isinstance(result, list):
            order: dict[str, Any] = next(
                order for order in cast("list[Any]", result) if "Smart watch" in order["products"]
            )
            wanted: dict[str, object] = {
                "order_number": order["order_number"],
                "lines": [{"line": 1, "quantity": 1}],
                "reason": "The screen is dead.",
            }
            return calls(("request_refund", wanted))
        return await self._say("A colleague will check your refund.", hear_text)

    async def _say(self, words: str, hear_text: HearText) -> ModelAnswer:
        for word in words.split(" "):
            await hear_text(f"{word} ")
            await asyncio.sleep(WORD_SECONDS)
        return says(words)


def _handlers(_: Settings, engine: AsyncEngine, live: LiveUpdateHub) -> Mapping[str, JobHandler]:
    runner = agent_runner(engine, KeywordModel(), live)
    return job_handlers(runner.open_work, FakePaymentProvider(engine), runner)


def create_browser_app() -> FastAPI:
    return create_app(build_handlers=_handlers)
