"""The Claude adapter against recorded-style answers of the API. Nothing leaves the machine."""

import json
from collections.abc import Callable, Mapping
from decimal import Decimal

import httpx2
import pytest
from anthropic import AsyncAnthropic

from resolvr.application.ports.conversations import TranscriptEntry
from resolvr.application.ports.language_model import (
    ModelAnswer,
    ModelTask,
    ModelUnavailableError,
    StopReason,
    ToolDefinition,
)
from resolvr.infrastructure.claude.claude_model import ClaudeModel

THINKING = {"type": "thinking", "thinking": "", "signature": "c2lnbmVk"}
CALL = {"type": "tool_use", "id": "toolu_1", "name": "get_order", "input": {"order_number": "D-1"}}
TASK = ModelTask(
    "You are a support agent.",
    (ToolDefinition("get_order", "Look up an order.", {"type": "object"}),),
    [TranscriptEntry("user", "Hello"), TranscriptEntry("system", "The time is 10:00.")],
)

type Handler = Callable[[httpx2.Request], httpx2.Response]


def _events(stop_reason: str, tool_json: str) -> str:
    usage = {
        "input_tokens": 1_000,
        "cache_creation_input_tokens": 2_000,
        "cache_read_input_tokens": 10_000,
        "output_tokens": 1,
    }
    message: dict[str, object] = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-6",
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": usage,
    }
    deltas = [
        ({**THINKING, "signature": ""}, {"type": "signature_delta", "signature": "c2lnbmVk"}),
        ({"type": "text", "text": ""}, {"type": "text_delta", "text": "One moment."}),
        ({**CALL, "input": {}}, {"type": "input_json_delta", "partial_json": tool_json}),
    ]
    events: list[Mapping[str, object]] = [{"type": "message_start", "message": message}]
    for index, (block, delta) in enumerate(deltas):
        events += [
            {"type": "content_block_start", "index": index, "content_block": block},
            {"type": "content_block_delta", "index": index, "delta": delta},
            {"type": "content_block_stop", "index": index},
        ]
    end = {"stop_reason": stop_reason, "stop_sequence": None}
    events += [
        {"type": "message_delta", "delta": end, "usage": {"output_tokens": 100}},
        {"type": "message_stop"},
    ]
    return "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events)


def _streams(stop_reason: str = "tool_use", tool_json: str = '{"order_number": "D-1"}') -> Handler:
    body = _events(stop_reason, tool_json)
    headers = {"content-type": "text/event-stream"}
    return lambda _: httpx2.Response(200, headers=headers, text=body)


async def _answer(handler: Handler, heard: list[str] | None = None) -> ModelAnswer:
    async def hear(text: str) -> None:
        if heard is not None:
            heard.append(text)

    transport = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    client = AsyncAnthropic(api_key="test", http_client=transport, max_retries=0)
    return await ClaudeModel(client, "claude-opus-5-6", "medium").answer(TASK, hear)


async def test_the_answer_comes_back_unchanged_with_its_cost() -> None:
    heard: list[str] = []
    answer = await _answer(_streams(), heard)
    # Exactly the API's own blocks: the next request must send them back as they were.
    assert answer.content == [THINKING, {"type": "text", "text": "One moment."}, CALL]
    assert answer.stop_reason is StopReason.TOOL_USE
    assert heard == ["One moment."]
    assert (answer.input_tokens, answer.cached_tokens, answer.output_tokens) == (
        13_000,
        10_000,
        100,
    )
    # 1000 x $4 + 2000 x $5 + 10000 x $0.20 + 100 x $20, for a million tokens.
    assert answer.cost_usd == Decimal("0.018")


async def test_the_request_is_strict_and_cached() -> None:
    sent: list[dict[str, object]] = []

    def record(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        return _streams()(request)

    await _answer(record)
    [body] = sent
    assert body["messages"] == [
        {"role": "user", "content": "Hello"},
        {"role": "system", "content": "The time is 10:00."},
    ]
    assert body["output_config"] == {"effort": "medium"}
    assert body["cache_control"] == {"type": "ephemeral"}
    assert '"strict": true' in json.dumps(body["tools"])
    # The current models answer 400 to each of these.
    assert not {"temperature", "tool_choice", "thinking"} & body.keys()


@pytest.mark.parametrize(
    ("stop_reason", "expected"),
    [
        ("end_turn", StopReason.DONE),
        ("refusal", StopReason.REFUSED),
        ("max_tokens", StopReason.UNUSABLE),
        ("schema_enforcement_failed", StopReason.UNUSABLE),
        ("something_new", StopReason.UNUSABLE),
    ],
)
async def test_stop_reasons(stop_reason: str, expected: StopReason) -> None:
    assert (await _answer(_streams(stop_reason))).stop_reason is expected


async def test_broken_tool_json_is_never_used() -> None:
    answer = await _answer(_streams(tool_json='{"order_number": nonsense'))
    assert answer.stop_reason is StopReason.UNUSABLE


@pytest.mark.parametrize("status", [400, 401, 429, 500, 529])
async def test_an_error_of_the_api_means_unavailable(status: int) -> None:
    with pytest.raises(ModelUnavailableError):
        await _answer(lambda _: httpx2.Response(status, json={"error": {"message": "no"}}))


async def test_no_connection_means_unavailable() -> None:
    def fail(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("no network", request=request)

    with pytest.raises(ModelUnavailableError):
        await _answer(fail)
