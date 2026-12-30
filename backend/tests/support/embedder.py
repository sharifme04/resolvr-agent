"""A stand-in for the embedding model: texts that share words lie close together."""

import hashlib
import math
import re
from collections.abc import Sequence

from resolvr.infrastructure.embeddings.text_embedder import VECTOR_SIZE, Vector


class WordEmbedder:
    def embed_question(self, question: str) -> Vector:
        vector = [0.0] * VECTOR_SIZE
        for word in re.findall(r"\w+", question.lower()):
            digest = hashlib.sha256(word.encode()).digest()
            vector[int.from_bytes(digest[:4]) % VECTOR_SIZE] += 1
        length = math.sqrt(sum(value * value for value in vector)) or 1
        return [value / length for value in vector]

    def embed_passages(self, passages: Sequence[str]) -> list[Vector]:
        return [self.embed_question(passage) for passage in passages]
