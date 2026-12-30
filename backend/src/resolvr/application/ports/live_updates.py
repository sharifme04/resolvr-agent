"""Telling open browser tabs what happens in a conversation right now.

Only a convenience: everything that matters is stored, and a reload shows it.
"""

from typing import Protocol
from uuid import UUID


class LiveUpdates(Protocol):
    async def model_started(self, conversation_id: UUID) -> None:
        """A new answer begins. Text that was heard before it is no longer valid."""
        ...

    async def text_written(self, conversation_id: UUID, text: str) -> None: ...

    async def tool_started(self, conversation_id: UUID, tool_name: str) -> None: ...

    async def conversation_changed(self, conversation_id: UUID) -> None:
        """Something was stored. Whoever listens should read the conversation again."""
        ...
