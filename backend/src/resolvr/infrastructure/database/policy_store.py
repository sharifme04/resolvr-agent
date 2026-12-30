"""Policy passages in PostgreSQL, found by meaning."""

import asyncio
import json
from collections.abc import Sequence
from typing import Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.domain.policy import PolicyPassage
from resolvr.domain.shop import Language
from resolvr.infrastructure.embeddings.text_embedder import TextEmbedder, Vector

PASSAGE_COUNT: Final = 5

# The inner query keeps the better language of each source; the outer one ranks them.
_SEARCH = text("""
    SELECT source, language, title, heading, body FROM (
        SELECT DISTINCT ON (source) source, language, title, heading, body,
               embedding <=> CAST(:question AS vector) AS distance
        FROM policy_passages
        ORDER BY source, distance
    ) AS best
    ORDER BY distance
    LIMIT :passage_count
""")

_INSERT = text("""
    INSERT INTO policy_passages (source, language, title, heading, body, embedding)
    VALUES (:source, :language, :title, :heading, :body, CAST(:embedding AS vector))
""")


class PostgresPolicySearch:
    def __init__(self, engine: AsyncEngine, embedder: TextEmbedder) -> None:
        self._engine = engine
        self._embedder = embedder

    async def search(self, question: str) -> list[PolicyPassage]:
        # Embedding keeps the processor busy, so it must not hold up the event loop.
        vector = await asyncio.to_thread(self._embedder.embed_question, question)
        values = {"question": _vector_text(vector), "passage_count": PASSAGE_COUNT}
        async with self._engine.connect() as connection:
            rows = await connection.execute(_SEARCH, values)
            return [
                PolicyPassage(row.source, Language(row.language), row.title, row.heading, row.body)
                for row in rows
            ]


async def replace_policies(
    owner_engine: AsyncEngine, embedder: TextEmbedder, passages: Sequence[PolicyPassage]
) -> None:
    """Swaps all policies at once; readers see the old ones or the new ones, never a mix."""
    texts = [f"{passage.title} - {passage.heading}\n{passage.body}" for passage in passages]
    vectors = await asyncio.to_thread(embedder.embed_passages, texts)
    rows = [
        {
            "source": passage.source,
            "language": passage.language.value,
            "title": passage.title,
            "heading": passage.heading,
            "body": passage.body,
            "embedding": _vector_text(vector),
        }
        for passage, vector in zip(passages, vectors, strict=True)
    ]
    async with owner_engine.begin() as connection:
        await connection.execute(text("DELETE FROM policy_passages"))
        await connection.execute(_INSERT, rows)


def _vector_text(vector: Vector) -> str:
    return json.dumps(vector)
