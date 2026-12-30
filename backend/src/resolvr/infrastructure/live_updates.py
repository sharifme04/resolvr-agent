"""Passes live updates from the workers to the open browser tabs of this process."""

import asyncio
from collections import defaultdict
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Final, Literal
from uuid import UUID

# A tab that falls this far behind loses updates; it reads the stored state anyway.
QUEUE_SIZE: Final = 1_000


@dataclass(frozen=True, slots=True)
class LiveUpdate:
    kind: Literal["thinking", "text", "tool", "changed"]
    value: str = ""


class LiveUpdateHub:
    def __init__(self) -> None:
        self._listeners: defaultdict[UUID, set[asyncio.Queue[LiveUpdate]]] = defaultdict(set)

    @contextmanager
    def listen(self, conversation_id: UUID) -> Generator[asyncio.Queue[LiveUpdate]]:
        queue: asyncio.Queue[LiveUpdate] = asyncio.Queue(QUEUE_SIZE)
        self._listeners[conversation_id].add(queue)
        try:
            yield queue
        finally:
            self._listeners[conversation_id].discard(queue)
            if not self._listeners[conversation_id]:
                del self._listeners[conversation_id]

    def has_listeners(self, conversation_id: UUID) -> bool:
        return conversation_id in self._listeners

    async def model_started(self, conversation_id: UUID) -> None:
        self._send(conversation_id, LiveUpdate("thinking"))

    async def text_written(self, conversation_id: UUID, text: str) -> None:
        self._send(conversation_id, LiveUpdate("text", text))

    async def tool_started(self, conversation_id: UUID, tool_name: str) -> None:
        self._send(conversation_id, LiveUpdate("tool", tool_name))

    async def conversation_changed(self, conversation_id: UUID) -> None:
        self._send(conversation_id, LiveUpdate("changed"))

    def _send(self, conversation_id: UUID, update: LiveUpdate) -> None:
        for queue in self._listeners.get(conversation_id, ()):
            if not queue.full():
                queue.put_nowait(update)
