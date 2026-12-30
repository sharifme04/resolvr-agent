"""Writing an amount of money for a reader."""

from typing import Final

from resolvr.domain.shop import Language

MINOR_PER_MAJOR: Final = 100
_SYMBOLS: Final = {"BDT": "৳"}
_GERMAN_SEPARATORS: Final = str.maketrans(",.", ".,")


def money_text(amount_minor: int, currency: str, language: Language = Language.ENGLISH) -> str:
    """For example `৳1,450`, or `৳1.450` in German. Whole amounts have no decimals."""
    major, minor = divmod(amount_minor, MINOR_PER_MAJOR)
    number = f"{major:,}" + (f".{minor:02}" if minor else "")
    if language is Language.GERMAN:
        number = number.translate(_GERMAN_SEPARATORS)
    symbol = _SYMBOLS.get(currency)
    return f"{symbol}{number}" if symbol else f"{number} {currency}"
