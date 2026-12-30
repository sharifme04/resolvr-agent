"""Finding the policy passages that answer a question."""

from typing import Protocol

from resolvr.domain.policy import PolicyPassage


class PolicySearch(Protocol):
    async def search(self, question: str) -> list[PolicyPassage]:
        """The best passages first, each source once, in the language that matched best."""
        ...
