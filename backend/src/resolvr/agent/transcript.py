"""Reading and extending the history that the model sees."""

import re
from datetime import datetime
from typing import Final

from resolvr.agent.tool import ToolResult
from resolvr.application.ports.conversations import Block, TranscriptEntry
from resolvr.domain.conversation import Author, Conversation, Message, Reply

_SOURCE: Final = re.compile(r"\s*\[([a-z-]+/[a-z-]+)\]")
_SOURCE_FIELD: Final = re.compile(r'"source": "([a-z-]+/[a-z-]+)"')
_NOTE_LABEL: Final = {Author.STAFF: "A member of staff wrote", Author.SYSTEM: "The shop told them"}


def open_calls(transcript: list[TranscriptEntry]) -> list[Block]:
    """Tool calls that still have no result."""
    if not transcript or transcript[-1].role != "assistant":
        return []
    return _blocks(transcript[-1].content, "tool_use")


def results_entry(results: list[tuple[Block, ToolResult]]) -> TranscriptEntry:
    """All results together: the model expects them in one message."""
    return TranscriptEntry(
        "user",
        [
            {
                "type": "tool_result",
                "tool_use_id": call["id"],
                "content": result.content,
                "is_error": result.is_error,
            }
            for call, result in results
        ],
    )


def news_entries(
    conversation: Conversation, unread: list[Message], now: datetime
) -> list[TranscriptEntry]:
    """What the customer wrote, and then what the shop knows, in the role that only it has."""
    written = [message.body for message in unread if message.author is Author.CUSTOMER]
    notes = [f"The time is {now:%Y-%m-%d %H:%M} UTC. The customer is {conversation.customer_name}."]
    notes += [
        f"{_NOTE_LABEL[message.author]}: {message.body}"
        for message in unread
        if message.author in _NOTE_LABEL
    ]
    blocks: list[Block] = [{"type": "text", "text": text} for text in written]
    return [TranscriptEntry("user", blocks), TranscriptEntry("system", "\n".join(notes))]


def reply_from(content: list[Block], transcript: list[TranscriptEntry]) -> Reply | None:
    """The words for the customer. A source counts only if a search really returned it."""
    text = "\n\n".join(block["text"] for block in _blocks(content, "text")).strip()
    if not text:
        return None
    known = _returned_sources(transcript)
    cited = [source for source in _SOURCE.findall(text) if source in known]
    return Reply(_SOURCE.sub("", text).strip(), tuple(dict.fromkeys(cited)))


def _returned_sources(transcript: list[TranscriptEntry]) -> set[str]:
    return {
        source
        for entry in transcript
        for result in _blocks(entry.content, "tool_result")
        for source in _SOURCE_FIELD.findall(result["content"])
    }


def _blocks(content: str | list[Block], kind: str) -> list[Block]:
    if isinstance(content, str):
        return []
    return [block for block in content if block.get("type") == kind]
