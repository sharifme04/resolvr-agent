"""The agent's tools, and running the calls that the model asks for."""

import time
from uuid import UUID

from pydantic import ValidationError

from resolvr.agent.tool import AnyTool, ToolContext, ToolResult
from resolvr.agent.tools.cancel_order import cancel_order_tool
from resolvr.agent.tools.get_order import get_order_tool
from resolvr.agent.tools.hand_over import hand_over_tool
from resolvr.agent.tools.list_orders import list_orders_tool
from resolvr.agent.tools.request_refund import request_refund_tool
from resolvr.agent.tools.search_policies import search_policies_tool
from resolvr.application.ports.conversations import Block, Step, StepKind
from resolvr.application.ports.language_model import ToolDefinition
from resolvr.application.ports.order_reader import OrderReader
from resolvr.application.ports.policy_search import PolicySearch
from resolvr.application.ports.unit_of_work import OpenUnitOfWork
from resolvr.domain.conversation import Conversation

MILLISECONDS = 1000


class ToolBox:
    def __init__(self, tools: tuple[AnyTool, ...]) -> None:
        self._tools = {tool.name: tool for tool in tools}
        # Always in the same order: a changed order would empty the provider's cache.
        self.definitions: tuple[ToolDefinition, ...] = tuple(tool.definition for tool in tools)

    async def run(
        self, call: Block, sandbox_id: UUID, conversation: Conversation, run_id: UUID
    ) -> tuple[ToolResult, Step]:
        started = time.monotonic()
        context = ToolContext(sandbox_id, conversation, run_id, call["id"])
        result = await self._result(call, context)
        duration = round((time.monotonic() - started) * MILLISECONDS)
        # Only a known name is stored: the name in the call is the model's text.
        name = call["name"] if call["name"] in self._tools else "unknown"
        return result, Step(StepKind.TOOL, result.outcome, duration, tool_name=name)

    async def _result(self, call: Block, context: ToolContext) -> ToolResult:
        tool = self._tools.get(call["name"])
        if tool is None:
            return ToolResult("There is no such tool.", "UNKNOWN_TOOL", is_error=True)
        try:
            tool_input = tool.input_type.model_validate(call["input"])
        except ValidationError as error:
            fields = ", ".join(".".join(map(str, e["loc"])) for e in error.errors())
            advice = f"The input is not valid. Check these fields and call again: {fields}"
            return ToolResult(advice, "INVALID_INPUT", is_error=True)
        return await tool.run(context, tool_input)


def build_tool_box(
    open_work: OpenUnitOfWork, orders: OrderReader, policies: PolicySearch
) -> ToolBox:
    return ToolBox(
        (
            list_orders_tool(orders),
            get_order_tool(orders),
            search_policies_tool(policies),
            request_refund_tool(open_work, orders),
            cancel_order_tool(open_work),
            hand_over_tool(),
        )
    )
