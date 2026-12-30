"""One passage of the shop's policies."""

from dataclasses import dataclass

from resolvr.domain.shop import Language


@dataclass(frozen=True, slots=True)
class PolicyPassage:
    source: str
    """Names the passage in every language, for example `refunds/time-limit`."""
    language: Language
    title: str
    heading: str
    body: str
