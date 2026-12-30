"""The staff's side: inbox, replies, who has a conversation, runs and numbers."""

from http import HTTPStatus
from typing import Annotated, Any, Final
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from resolvr.api.conversation_views import NewMessage
from resolvr.api.problem_details import ProblemDetails, ProblemError
from resolvr.api.session import DEMO_STAFF, CurrentSandbox
from resolvr.api.staff_views import InboxEntryView, InboxView, MetricsView, RunList, RunView
from resolvr.api.stores import open_unit_of_work, staff_reader
from resolvr.application.ports.staff_reader import StaffReader
from resolvr.application.ports.unit_of_work import OpenUnitOfWork
from resolvr.application.staff_conversation import (
    StaffMessage,
    StaffProblem,
    change_conversation_status,
    send_staff_message,
)
from resolvr.domain.conversation import ConversationStatus

router = APIRouter(
    prefix="/staff",
    tags=["staff"],
    responses={HTTPStatus.UNAUTHORIZED: {"model": ProblemDetails}},
)

OpenWork = Annotated[OpenUnitOfWork, Depends(open_unit_of_work)]
Reader = Annotated[StaffReader, Depends(staff_reader)]
# Any: the type that FastAPI itself uses here.
CHANGE_PROBLEMS: Final[dict[int | str, dict[str, Any]]] = {
    HTTPStatus.NOT_FOUND: {"model": ProblemDetails},
    HTTPStatus.CONFLICT: {"model": ProblemDetails},
}


class StatusChange(BaseModel):
    status: ConversationStatus


@router.get("/conversations")
async def list_conversations(sandbox: CurrentSandbox, reader: Reader) -> InboxView:
    entries = await reader.inbox(sandbox.id)
    return InboxView(items=[InboxEntryView.model_validate(entry) for entry in entries])


@router.post(
    "/conversations/{conversation_id}/messages",
    status_code=HTTPStatus.ACCEPTED,
    responses=CHANGE_PROBLEMS,
)
async def reply(
    conversation_id: UUID, body: NewMessage, sandbox: CurrentSandbox, open_work: OpenWork
) -> None:
    message = StaffMessage(body.id, body.body, DEMO_STAFF)
    _raise(await send_staff_message(open_work, sandbox.id, conversation_id, message))


@router.post(
    "/conversations/{conversation_id}/status",
    status_code=HTTPStatus.ACCEPTED,
    responses=CHANGE_PROBLEMS,
)
async def change_status(
    conversation_id: UUID, body: StatusChange, sandbox: CurrentSandbox, open_work: OpenWork
) -> None:
    address = (sandbox.id, conversation_id)
    _raise(await change_conversation_status(open_work, address, body.status, DEMO_STAFF))


@router.get("/conversations/{conversation_id}/runs")
async def list_runs(conversation_id: UUID, sandbox: CurrentSandbox, reader: Reader) -> RunList:
    """Newest first. Empty for an unknown conversation."""
    runs = await reader.runs(sandbox.id, conversation_id)
    return RunList(items=[RunView.model_validate(run) for run in runs])


@router.get("/metrics")
async def read_metrics(sandbox: CurrentSandbox, reader: Reader) -> MetricsView:
    return MetricsView.model_validate(await reader.metrics(sandbox.id))


def _raise(problem: StaffProblem | None) -> None:
    if problem is None:
        return
    is_missing = problem is StaffProblem.CONVERSATION_NOT_FOUND
    raise ProblemError(HTTPStatus.NOT_FOUND if is_missing else HTTPStatus.CONFLICT, problem.value)
