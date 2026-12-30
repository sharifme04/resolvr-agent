"""A stand-in for the language model that follows a script.

It refuses a history that the real API would refuse, so every test of the agent also
checks the history that the agent sends.
"""

from collections.abc import Awaitable, Callable, Mapping
from decimal import Decimal
from itertools import pairwise
from uuid import uuid4

from resolvr.application.ports.conversations import Block, TranscriptEntry
from resolvr.application.ports.language_model import (
    HearText,
    ModelAnswer,
    ModelTask,
    StopReason,
)

CALL_COST = Decimal("0.01")

type Line = ModelAnswer | Exception | Callable[[], Awaitable[ModelAnswer]]


def answers(
    *content: Block, stop_reason: StopReason = StopReason.DONE, cost: Decimal = CALL_COST
) -> ModelAnswer:
    return ModelAnswer(list(content), stop_reason, 1_000, 800, 50, cost)


def says(text: str, stop_reason: StopReason = StopReason.DONE) -> ModelAnswer:
    return answers({"type": "text", "text": text}, stop_reason=stop_reason)


def calls(*wanted: tuple[str, Mapping[str, object]], cost: Decimal = CALL_COST) -> ModelAnswer:
    blocks: list[Block] = [
        {"type": "tool_use", "id": f"toolu_{uuid4().hex}", "name": name, "input": tool_input}
        for name, tool_input in wanted
    ]
    return answers(*blocks, stop_reason=StopReason.TOOL_USE, cost=cost)


class ScriptedModel:
    name = "scripted"

    def __init__(self, *lines: Line) -> None:
        self.lines = list(lines)
        self.seen: list[TranscriptEntry] = []

    async def answer(self, task: ModelTask, hear_text: HearText) -> ModelAnswer:
        check_history(task.transcript)
        assert task.transcript[: len(self.seen)] == self.seen, "the history was rewritten"
        self.seen = task.transcript
        line = self.lines.pop(0)
        if isinstance(line, Exception):
            raise line
        answer = line if isinstance(line, ModelAnswer) else await line()
        for block in answer.content:
            if block["type"] == "text":
                await hear_text(block["text"])
        return answer

    @property
    def last_results(self) -> list[str]:
        """What the most recent tool calls returned."""
        content = self.seen[-1].content
        assert isinstance(content, list)
        return [block["content"] for block in content if block["type"] == "tool_result"]


def check_history(transcript: list[TranscriptEntry]) -> None:
    assert transcript[0].role == "user"
    assert transcript[-1].role != "assistant"
    assert all(entry.content for entry in transcript), "an entry is empty"
    for entry, following in pairwise(transcript):
        if following.role == "system":
            assert entry.role == "user", "a note must follow a user message"
        if entry.role == "system":
            assert following.role == "assistant", "only an answer may follow a note"
        if entry.role == "assistant":
            assert following.role == "user"
            assert _ids(entry, "tool_use", "id") == _ids(following, "tool_result", "tool_use_id")


def _ids(entry: TranscriptEntry, kind: str, field: str) -> list[str]:
    content = entry.content
    return [b[field] for b in content if b["type"] == kind] if isinstance(content, list) else []
