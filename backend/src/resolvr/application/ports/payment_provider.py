"""The company that moves the money."""

from enum import Enum, auto
from typing import Protocol


class PaymentResult(Enum):
    PAID = auto()
    REFUSED = auto()
    UNKNOWN = auto()
    """No clear answer. The money may have moved, so it is never treated as a failure."""


class PaymentProvider(Protocol):
    async def send_refund(
        self, idempotency_key: str, amount_minor: int, currency: str
    ) -> PaymentResult:
        """The same key again never moves money twice (BR-08)."""
        ...
