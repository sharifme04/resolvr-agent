"""Claude, through the official SDK."""

import logging
from typing import Any, Final, Literal, cast

from anthropic import AnthropicError, APIStatusError, AsyncAnthropic
from anthropic.types import Message, MessageParam, ToolParam

from resolvr.application.ports.conversations import Block
from resolvr.application.ports.language_model import (
    HearText,
    ModelAnswer,
    ModelTask,
    ModelUnavailableError,
    StopReason,
    ToolDefinition,
)
from resolvr.infrastructure.claude.pricing import PRICES, TokenUse, cost_usd

logger = logging.getLogger(__name__)

# Support replies are short; the rest is room for the model's thinking.
MAX_OUTPUT_TOKENS: Final = 8_000

type Effort = Literal["low", "medium", "high"]

# Every other reason means that the answer is cut short or does not follow the schema.
_STOP_REASONS: Final = {
    "end_turn": StopReason.DONE,
    "tool_use": StopReason.TOOL_USE,
    "refusal": StopReason.REFUSED,
}


class ClaudeModel:
    def __init__(self, client: AsyncAnthropic, name: str, effort: Effort) -> None:
        self._client = client
        self._name = name
        self._effort: Effort = effort
        # An unknown model has no price, and then no spending limit would hold.
        self._price = PRICES[name]

    @property
    def name(self) -> str:
        return self._name

    async def answer(self, task: ModelTask, hear_text: HearText) -> ModelAnswer:
        try:
            message = await self._stream(task, hear_text)
        except ValueError:
            # The SDK could not read the model's JSON. Nothing in it may be used.
            return ModelAnswer([], StopReason.UNUSABLE, 0, 0, 0, cost_usd(self._price, _NO_USE))
        # TypeError is what the SDK raises when it has no key and no sign-in.
        except (AnthropicError, TypeError) as error:
            status = error.status_code if isinstance(error, APIStatusError) else None
            logger.error("model_unavailable type=%s status=%s", type(error).__name__, status)
            raise ModelUnavailableError from error
        return self._read(message)

    async def _stream(self, task: ModelTask, hear_text: HearText) -> Message:
        async with self._client.messages.stream(
            model=self._name,
            max_tokens=MAX_OUTPUT_TOKENS,
            output_config={"effort": self._effort},
            # Two cache marks: the instructions for every conversation, and with the
            # top-level one the whole history of this conversation.
            cache_control={"type": "ephemeral"},
            system=[
                {
                    "type": "text",
                    "text": task.system_prompt,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            tools=[_tool_param(tool) for tool in task.tools],
            messages=[
                cast("MessageParam", {"role": entry.role, "content": entry.content})
                for entry in task.transcript
            ],
        ) as stream:
            async for text in stream.text_stream:
                await hear_text(text)
            return await stream.get_final_message()

    def _read(self, message: Message) -> ModelAnswer:
        usage = message.usage
        use = TokenUse(
            fresh_input=usage.input_tokens,
            cache_write=usage.cache_creation_input_tokens or 0,
            cached_input=usage.cache_read_input_tokens or 0,
            output=usage.output_tokens,
        )
        return ModelAnswer(
            content=[_block(block.to_dict(mode="json")) for block in message.content],
            stop_reason=_STOP_REASONS.get(message.stop_reason or "", StopReason.UNUSABLE),
            input_tokens=use.fresh_input + use.cache_write + use.cached_input,
            cached_tokens=use.cached_input,
            output_tokens=use.output,
            cost_usd=cost_usd(self._price, use),
        )


_NO_USE: Final = TokenUse(0, 0, 0, 0)


def _tool_param(tool: ToolDefinition) -> ToolParam:
    return {
        "name": tool.name,
        "description": tool.description,
        # Any: the SDK describes a schema more narrowly than JSON Schema does.
        "input_schema": cast("Any", tool.input_schema),
        "strict": True,
    }


def _block(block: dict[str, object]) -> Block:
    # The SDK adds this field for its own use; the API does not accept it back.
    return {key: value for key, value in block.items() if key != "parsed_output"}
