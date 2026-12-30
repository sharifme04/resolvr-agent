"""The staff's approval queue."""

from datetime import datetime
from http import HTTPStatus
from typing import Annotated, Final
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from resolvr.api.problem_details import ProblemDetails, ProblemError
from resolvr.api.session import CurrentSandbox
from resolvr.application.decide_approval import (
    Decision,
    DecisionProblem,
    StaffDecision,
    decide_approval,
)
from resolvr.application.ports.approval_queue import ApprovalQueue
from resolvr.application.ports.unit_of_work import Actor, ActorKind, OpenUnitOfWork
from resolvr.domain.refund import ApprovalCause, RefundStatus
from resolvr.infrastructure.database.approval_queue import PostgresApprovalQueue
from resolvr.infrastructure.database.unit_of_work import unit_of_work_opener

NOTE_MAX_CHARS: Final = 500
# The demo has no staff accounts: the visitor plays this one (plan §10).
DEMO_STAFF: Final = Actor(ActorKind.STAFF, "demo_staff")

router = APIRouter(
    prefix="/staff/approvals",
    tags=["staff"],
    responses={HTTPStatus.UNAUTHORIZED: {"model": ProblemDetails}},
)


class ApprovalLineView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str
    quantity: int
    amount_minor: int


class ApprovalView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    refund_id: UUID
    order_number: str
    customer_name: str
    amount_minor: int
    currency: str
    reason: str
    cause: ApprovalCause
    requested_at: datetime
    lines: list[ApprovalLineView]


class ApprovalList(BaseModel):
    items: list[ApprovalView]


class DecisionBody(BaseModel):
    decision: Decision
    note: str = Field(default="", max_length=NOTE_MAX_CHARS)


class DecisionView(BaseModel):
    refund_status: RefundStatus


def approval_queue(request: Request) -> ApprovalQueue:
    return PostgresApprovalQueue(request.app.state.engine)


def open_unit_of_work(request: Request) -> OpenUnitOfWork:
    return unit_of_work_opener(request.app.state.engine)


@router.get("")
async def list_approvals(
    sandbox: CurrentSandbox, queue: Annotated[ApprovalQueue, Depends(approval_queue)]
) -> ApprovalList:
    approvals = await queue.list_open(sandbox.id)
    return ApprovalList(items=[ApprovalView.model_validate(approval) for approval in approvals])


@router.post(
    "/{approval_id}/decision",
    responses={
        HTTPStatus.NOT_FOUND: {"model": ProblemDetails},
        HTTPStatus.CONFLICT: {"model": ProblemDetails},
    },
)
async def decide(
    approval_id: UUID,
    body: DecisionBody,
    sandbox: CurrentSandbox,
    open_work: Annotated[OpenUnitOfWork, Depends(open_unit_of_work)],
) -> DecisionView:
    answer = StaffDecision(body.decision, DEMO_STAFF, body.note)
    result = await decide_approval(open_work, sandbox.id, approval_id, answer)
    if isinstance(result, RefundStatus):
        return DecisionView(refund_status=result)
    is_missing = result is DecisionProblem.APPROVAL_NOT_FOUND
    status = HTTPStatus.NOT_FOUND if is_missing else HTTPStatus.CONFLICT
    raise ProblemError(status, result.value)
