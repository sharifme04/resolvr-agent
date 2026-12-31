"""A conversation between a test's customer and the agent."""

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.agent.run_loop import AgentRunner
from resolvr.agent.tool_box import build_tool_box
from resolvr.application.ports.language_model import LanguageModel
from resolvr.application.send_message import (
    CustomerMessage,
    MessageProblem,
    send_customer_message,
)
from resolvr.application.start_conversation import start_conversation
from resolvr.domain.conversation import ConversationStatus
from resolvr.infrastructure.database.order_reader import PostgresOrderReader
from resolvr.infrastructure.database.policy_store import PostgresPolicySearch
from resolvr.infrastructure.database.unit_of_work import unit_of_work_opener
from resolvr.infrastructure.live_updates import LiveUpdateHub
from tests.support.embedder import WordEmbedder
from tests.support.model import ScriptedModel
from tests.support.shop import TestShop

UNLIMITED_USD = Decimal(1_000_000)


def agent_runner(
    engine: AsyncEngine, model: LanguageModel, live: LiveUpdateHub | None = None
) -> AgentRunner:
    live = live or LiveUpdateHub()
    open_work = unit_of_work_opener(engine, live)
    policies = PostgresPolicySearch(engine, WordEmbedder())
    tools = build_tool_box(open_work, PostgresOrderReader(engine), policies)
    return AgentRunner(open_work, model, tools, live, UNLIMITED_USD)


@dataclass(frozen=True)
class TestChat:
    __test__ = False

    shop: TestShop
    id: UUID
    model: ScriptedModel
    runner: AgentRunner

    async def write(self, body: str) -> MessageProblem | None:
        message = CustomerMessage(uuid4(), body)
        return await send_customer_message(
            self.runner.open_work, self.shop.sandbox_id, self.id, message
        )

    async def unfinished_runs(self) -> list[UUID]:
        query = "SELECT id FROM agent_runs WHERE status IN ('queued', 'running')"
        return [run for run in await self.shop.values(query) if isinstance(run, UUID)]

    async def let_agent_work(self) -> None:
        """Does the queued run, as a worker would."""
        [run_id] = await self.unfinished_runs()
        await self.runner.run(self.shop.sandbox_id, run_id)

    async def ask(self, body: str) -> None:
        assert await self.write(body) is None
        await self.let_agent_work()

    async def set_status(self, status: ConversationStatus) -> None:
        async with self.runner.open_work(self.shop.sandbox_id) as work:
            await work.conversations.change_status(self.id, status)

    async def messages(self) -> list[tuple[object, object]]:
        authors = await self.shop.values("SELECT author FROM messages ORDER BY sequence")
        bodies = await self.shop.values("SELECT body FROM messages ORDER BY sequence")
        return list(zip(authors, bodies, strict=True))

    async def outcomes(self) -> list[object]:
        return await self.shop.values("SELECT outcome FROM agent_runs ORDER BY started_at")


async def open_chat(shop: TestShop, model: ScriptedModel) -> TestChat:
    runner = agent_runner(shop.engine, model)
    conversation = await start_conversation(runner.open_work, shop.sandbox_id, shop.customer_id)
    assert conversation is not None
    return TestChat(shop, conversation.id, model, runner)
