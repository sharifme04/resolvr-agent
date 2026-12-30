"""The customer's side of a conversation."""

from collections.abc import AsyncGenerator
from http import HTTPStatus
from typing import Annotated, Final
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, StringConstraints

from resolvr.api.conversation_views import ConversationView
from resolvr.api.live_stream import event_stream
from resolvr.api.problem_details import ProblemDetails, ProblemError
from resolvr.api.session import CurrentSandbox
from resolvr.api.stores import conversation_reader, open_unit_of_work
from resolvr.application.ports.conversation_reader import ConversationReader
from resolvr.application.ports.unit_of_work import OpenUnitOfWork
from resolvr.application.send_message import (
    CustomerMessage,
    MessageProblem,
    send_customer_message,
)
from resolvr.application.start_conversation import start_conversation
from resolvr.domain.limits import MESSAGE_MAX_CHARS

PROBLEM_STATUS: Final = {
    MessageProblem.CONVERSATION_NOT_FOUND: HTTPStatus.NOT_FOUND,
    MessageProblem.CONVERSATION_CLOSED: HTTPStatus.CONFLICT,
    MessageProblem.MESSAGE_LIMIT_REACHED: HTTPStatus.TOO_MANY_REQUESTS,
}

router = APIRouter(
    prefix="/conversations",
    tags=["conversations"],
    responses={
        HTTPStatus.UNAUTHORIZED: {"model": ProblemDetails},
        HTTPStatus.NOT_FOUND: {"model": ProblemDetails},
    },
)

OpenWork = Annotated[OpenUnitOfWork, Depends(open_unit_of_work)]
Reader = Annotated[ConversationReader, Depends(conversation_reader)]


class NewConversation(BaseModel):
    customer_id: UUID


class StartedConversation(BaseModel):
    id: UUID


class NewMessage(BaseModel):
    id: UUID
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MESSAGE_MAX_CHARS)
    ]


@router.post("", status_code=HTTPStatus.CREATED)
async def start(
    body: NewConversation, sandbox: CurrentSandbox, open_work: OpenWork
) -> StartedConversation:
    conversation = await start_conversation(open_work, sandbox.id, body.customer_id)
    if conversation is None:
        raise ProblemError(HTTPStatus.NOT_FOUND, "CUSTOMER_NOT_FOUND")
    return StartedConversation(id=conversation.id)


@router.get("/{conversation_id}")
async def read(conversation_id: UUID, sandbox: CurrentSandbox, reader: Reader) -> ConversationView:
    conversation = await reader.read(sandbox.id, conversation_id)
    if conversation is None:
        raise ProblemError(HTTPStatus.NOT_FOUND, MessageProblem.CONVERSATION_NOT_FOUND)
    return ConversationView.model_validate(conversation)


@router.post(
    "/{conversation_id}/messages",
    status_code=HTTPStatus.ACCEPTED,
    responses={
        HTTPStatus.CONFLICT: {"model": ProblemDetails},
        HTTPStatus.TOO_MANY_REQUESTS: {"model": ProblemDetails},
    },
)
async def send_message(
    conversation_id: UUID, body: NewMessage, sandbox: CurrentSandbox, open_work: OpenWork
) -> None:
    message = CustomerMessage(body.id, body.body)
    problem = await send_customer_message(open_work, sandbox.id, conversation_id, message)
    if problem is not None:
        raise ProblemError(PROBLEM_STATUS[problem], problem.value)


@router.get("/{conversation_id}/events", response_class=StreamingResponse)
async def listen(
    conversation_id: UUID, request: Request, sandbox: CurrentSandbox, reader: Reader
) -> StreamingResponse:
    """Server-sent events: `text`, `tool` and `changed`."""
    await read(conversation_id, sandbox, reader)
    events: AsyncGenerator[str] = event_stream(request.app.state.live_updates, conversation_id)
    headers = {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}
    return StreamingResponse(events, media_type="text/event-stream", headers=headers)
