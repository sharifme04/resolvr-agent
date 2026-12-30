"""Turns text into vectors, so that texts with a similar meaning lie close together."""

from collections.abc import Sequence
from typing import Final, Protocol

VECTOR_SIZE: Final = 384

type Vector = list[float]


class TextEmbedder(Protocol):
    """Questions and passages are embedded differently, so each has its own method."""

    def embed_question(self, question: str) -> Vector: ...

    def embed_passages(self, passages: Sequence[str]) -> list[Vector]: ...
