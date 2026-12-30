"""The exact history that the model sees. Entries are only ever added."""

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from resolvr.application.ports.conversations import TranscriptEntry

_READ = text("""
    SELECT role, content FROM transcript_entries
    WHERE conversation_id = :id ORDER BY position
""")

# Two workers that both think they own the run would choose the same position, and the
# primary key then stops the second one.
_APPEND = text("""
    INSERT INTO transcript_entries (conversation_id, position, sandbox_id, role, content)
    SELECT :id, count(*), current_sandbox_id(), :role, CAST(:content AS json)
    FROM transcript_entries WHERE conversation_id = :id
""")


class PostgresTranscripts:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def read(self, conversation_id: UUID) -> list[TranscriptEntry]:
        rows = await self._connection.execute(_READ, {"id": conversation_id})
        return [TranscriptEntry(row.role, row.content) for row in rows]

    async def append(self, conversation_id: UUID, entries: list[TranscriptEntry]) -> None:
        for entry in entries:
            content = json.dumps(entry.content, ensure_ascii=False)
            values = {"id": conversation_id, "role": entry.role, "content": content}
            await self._connection.execute(_APPEND, values)
