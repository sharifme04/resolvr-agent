"""The language model, as the agent sees it."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Any, Protocol

from resolvr.application.ports.conversations import Block, TranscriptEntry


class StopReason(StrEnum):
    DONE = "done"
    TOOL_USE = "tool_use"
    REFUSED = "refused"
    UNUSABLE = "unusable"
    """Cut short or not following the tool's schema. Nothing in it may be used."""


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    name: str
    description: str
    # Any: a JSON schema.
    input_schema: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ModelTask:
    system_prompt: str
    tools: tuple[ToolDefinition, ...]
    transcript: list[TranscriptEntry]


@dataclass(frozen=True, slots=True)
class ModelAnswer:
    content: list[Block]
    stop_reason: StopReason
    input_tokens: int
    cached_tokens: int
    output_tokens: int
    cost_usd: Decimal


class ModelUnavailableError(Exception):
    """The model could not be reached, also after the retries of its client."""


type HearText = Callable[[str], Awaitable[None]]


class LanguageModel(Protocol):
    @property
    def name(self) -> str: ...

    async def answer(self, task: ModelTask, hear_text: HearText) -> ModelAnswer:
        """Raises `ModelUnavailableError`. Text is passed on while it is written."""
        ...
