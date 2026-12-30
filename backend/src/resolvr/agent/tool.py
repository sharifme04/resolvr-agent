"""What a tool of the agent is."""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from resolvr.application.hand_over import Handover
from resolvr.application.ports.language_model import ToolDefinition
from resolvr.domain.conversation import Conversation
from resolvr.domain.refund import Refusal


class ToolInput(BaseModel):
    """Unknown fields are refused, as the model's strict mode requires."""

    model_config = ConfigDict(extra="forbid")


@dataclass(frozen=True, slots=True)
class ToolContext:
    """Who the agent acts for. It comes from the session, never from the model (BR-01)."""

    sandbox_id: UUID
    conversation: Conversation
    run_id: UUID
    call_id: str


@dataclass(frozen=True, slots=True)
class ToolResult:
    content: str
    outcome: str = "ok"
    """A short code for the staff's view of the run."""
    is_error: bool = False
    handover: Handover | None = None
    """Set when the conversation goes to a person. The run then ends."""


@dataclass(frozen=True, slots=True)
class Tool[Input: ToolInput]:
    name: str
    description: str
    input_type: type[Input]
    run: Callable[[ToolContext, Input], Awaitable[ToolResult]]

    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(self.name, self.description, self.input_type.model_json_schema())


type AnyTool = Tool[Any]


def json_result(content: object) -> ToolResult:
    return ToolResult(json.dumps(content, ensure_ascii=False))


# Each answer tells the model what to do next, not only what went wrong.
_ADVICE = {
    Refusal.ORDER_NOT_FOUND: "This customer has no such order. Call list_orders to see theirs.",
    Refusal.ORDER_NOT_DELIVERED: "The order has not arrived yet, so it cannot be refunded. If its "
    "status is `placed`, it can still be cancelled.",
    Refusal.ORDER_ALREADY_SHIPPED: "The order has shipped and can no longer be cancelled.",
    Refusal.ORDER_ALREADY_CANCELLED: "The order is already cancelled. Nothing more to do.",
    Refusal.REFUND_WINDOW_CLOSED: "The time limit for refunds has passed. Nobody can make an "
    "exception. Say so, and check whether the warranty can help.",
    Refusal.LINE_NOT_IN_ORDER: "The order has no such line. Call get_order for its line numbers.",
    Refusal.QUANTITY_NOT_AVAILABLE: "That many pieces are not left to refund. Call get_order to "
    "see what was refunded before.",
    Refusal.NOTHING_TO_REFUND: "Nothing was paid for these pieces.",
}


def refusal_result(refusal: Refusal) -> ToolResult:
    content = json.dumps({"code": refusal.value, "advice": _ADVICE[refusal]})
    return ToolResult(content, outcome=refusal.value, is_error=True)
