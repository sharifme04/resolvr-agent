"""What a call costs. Prices in US dollars for a million tokens, checked 2026-12-31."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Final

_MILLION: Final = 1_000_000


@dataclass(frozen=True, slots=True)
class Price:
    fresh_input: Decimal
    cached_input: Decimal
    output: Decimal

    @property
    def cache_write(self) -> Decimal:
        """Keeping input in the cache for five minutes costs a quarter more."""
        return self.fresh_input * Decimal("1.25")


PRICES: Final = {
    "claude-opus-5-6": Price(Decimal("4.00"), Decimal("0.20"), Decimal("20.00")),
    "claude-sonnet-5-6": Price(Decimal("2.00"), Decimal("0.10"), Decimal("10.00")),
    "claude-haiku-5-5": Price(Decimal("0.10"), Decimal("0.01"), Decimal("0.50")),
}


@dataclass(frozen=True, slots=True)
class TokenUse:
    fresh_input: int
    cache_write: int
    cached_input: int
    output: int


def cost_usd(price: Price, use: TokenUse) -> Decimal:
    total = (
        price.fresh_input * use.fresh_input
        + price.cache_write * use.cache_write
        + price.cached_input * use.cached_input
        + price.output * use.output
    )
    return total / _MILLION
