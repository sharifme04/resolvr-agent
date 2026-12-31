"""Builds the background work: the agent, its model and the payments."""

from collections.abc import Callable, Mapping

from anthropic import AsyncAnthropic
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.agent.run_loop import AgentRunner
from resolvr.agent.tool_box import build_tool_box
from resolvr.infrastructure.claude.claude_model import ClaudeModel
from resolvr.infrastructure.database.order_reader import PostgresOrderReader
from resolvr.infrastructure.database.policy_store import PostgresPolicySearch
from resolvr.infrastructure.database.unit_of_work import unit_of_work_opener
from resolvr.infrastructure.embeddings.e5_embedder import E5Embedder
from resolvr.infrastructure.live_updates import LiveUpdateHub
from resolvr.infrastructure.payments.fake_provider import FakePaymentProvider
from resolvr.settings import Settings
from resolvr.worker.job_loop import JobHandler
from resolvr.worker.workers import job_handlers

type BuildJobHandlers = Callable[[Settings, AsyncEngine, LiveUpdateHub], Mapping[str, JobHandler]]


def build_job_handlers(
    settings: Settings, engine: AsyncEngine, live: LiveUpdateHub
) -> Mapping[str, JobHandler]:
    runner = build_agent_runner(settings, engine, live)
    return job_handlers(runner.open_work, FakePaymentProvider(engine), runner)


def build_agent_runner(settings: Settings, engine: AsyncEngine, live: LiveUpdateHub) -> AgentRunner:
    """The agent as it runs in production. The evals use it too."""
    open_work = unit_of_work_opener(engine, live)
    policies = PostgresPolicySearch(engine, E5Embedder())
    tools = build_tool_box(open_work, PostgresOrderReader(engine), policies)
    key = settings.anthropic_api_key
    client = AsyncAnthropic(api_key=key.get_secret_value() if key else None)
    model = ClaudeModel(client, settings.model, settings.effort)
    return AgentRunner(open_work, model, tools, live, settings.daily_cap_usd)
