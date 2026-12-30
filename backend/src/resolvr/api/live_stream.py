"""Live updates as server-sent events."""

import asyncio
import json
from collections.abc import AsyncGenerator
from typing import Final
from uuid import UUID

from resolvr.infrastructure.live_updates import LiveUpdateHub

# Often enough that no proxy on the way closes a quiet connection.
HEARTBEAT_SECONDS: Final = 15


async def event_stream(hub: LiveUpdateHub, conversation_id: UUID) -> AsyncGenerator[str]:
    with hub.listen(conversation_id) as updates:
        # The first event makes the browser read the state that it may have missed.
        yield _event("changed", "")
        while True:
            try:
                update = await asyncio.wait_for(updates.get(), HEARTBEAT_SECONDS)
            except TimeoutError:
                yield ": still here\n\n"
            else:
                yield _event(update.kind, update.value)


def _event(kind: str, value: str) -> str:
    # As JSON, because a line break in the text would end the event.
    return f"event: {kind}\ndata: {json.dumps(value)}\n\n"
