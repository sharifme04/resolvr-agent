"""What the tools share that change an order."""

from resolvr.agent.tool import ToolContext, ToolResult, json_result, refusal_result
from resolvr.application.ports.unit_of_work import Actor, ActorKind
from resolvr.application.record_refund import RefundOrigin
from resolvr.application.request_refund import OrderAddress
from resolvr.domain.money import money_text
from resolvr.domain.refund import Refund, RefundStatus, Refusal

REASON_MAX_CHARS = 500


def agent_actor(context: ToolContext) -> Actor:
    return Actor(ActorKind.AGENT, "agent", context.run_id)


def order_address(context: ToolContext, order_number: str) -> OrderAddress:
    return OrderAddress(context.sandbox_id, context.conversation.customer_id, order_number)


def refund_origin(context: ToolContext, reason: str) -> RefundOrigin:
    return RefundOrigin(
        actor=agent_actor(context),
        reason=reason.strip()[:REASON_MAX_CHARS] or "No reason given",
        # The call's own id: running the call again after a crash changes nothing.
        idempotency_key=context.call_id,
        conversation_id=context.conversation.id,
    )


def refund_result(refund: Refund | Refusal) -> ToolResult:
    if isinstance(refund, Refusal):
        return refusal_result(refund)
    # BR-09: the model must not read "approved" as "paid".
    meaning = (
        "Waits for a member of staff, usually within one working day. Not approved yet."
        if refund.status is RefundStatus.AWAITING_APPROVAL
        else "Approved. The payment is being sent; the customer is told here when it is paid."
    )
    result = json_result(
        {
            "status": refund.status,
            "amount": money_text(refund.amount_minor, refund.currency),
            "meaning": meaning,
        }
    )
    return ToolResult(result.content, outcome=refund.status.value)
