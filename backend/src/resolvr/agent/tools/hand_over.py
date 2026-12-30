"""Tool: passing the conversation to a person."""

from typing import Literal

from resolvr.agent.tool import Tool, ToolContext, ToolInput, ToolResult
from resolvr.application.hand_over import Handover
from resolvr.domain.conversation import HandoverReason

DESCRIPTION = """Pass the conversation to a member of staff. Your part then ends, and the customer \
is told that a person takes over. Use it when the customer asks for a person, when a policy says \
that staff do the work (for example an address change, an exchange or a warranty repair), or when \
you cannot solve the problem. `summary` is for staff: in two or three English sentences, say what \
the customer wants, what you found and what is left to do."""


class HandOverInput(ToolInput):
    reason: Literal["customer_asked", "staff_task", "unclear", "policy_unknown", "complaint"]
    summary: str


def hand_over_tool() -> Tool[HandOverInput]:
    async def run(_: ToolContext, asked: HandOverInput) -> ToolResult:
        # Only the wish is returned: the loop hands over and saves this result together.
        handover = Handover(HandoverReason(asked.reason), asked.summary)
        return ToolResult("Handed over to staff.", asked.reason, handover=handover)

    return Tool("hand_over", DESCRIPTION, HandOverInput, run)
