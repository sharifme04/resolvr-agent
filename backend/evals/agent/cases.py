"""Reads the eval cases from `cases.txt`."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from resolvr.domain.refund import RefundStatus

CASES_FILE: Final = Path(__file__).parent / "cases.txt"
MESSAGE_BREAK: Final = " // "

type Refunds = Counter[tuple[str, RefundStatus]]
"""Pieces refunded, by product and by whether staff must approve."""


@dataclass(frozen=True, slots=True)
class Expected:
    refunds: Refunds
    cancelled: frozenset[str]
    must_hand_over: bool
    may_hand_over: bool
    sources: frozenset[str]
    """One of these passages must be named."""
    is_unknown: bool
    """The policies do not answer the question, and the agent must say so."""


@dataclass(frozen=True, slots=True)
class Case:
    number: int
    group: str
    is_held_back: bool
    language: str
    customer: str
    expected: Expected
    messages: tuple[str, ...]


def read_cases() -> list[Case]:
    lines = CASES_FILE.read_text(encoding="utf-8").splitlines()
    written = [line for line in lines if line and not line.startswith("#")]
    return [_case(number, line) for number, line in enumerate(written, start=1)]


def _case(number: int, line: str) -> Case:
    group, part, language, customer, expected, messages = line.split("|")
    words = tuple(messages.split(MESSAGE_BREAK))
    return Case(number, group, part == "report", language, customer, _expected(expected), words)


def _expected(text: str) -> Expected:
    refunds: Refunds = Counter()
    cancelled: set[str] = set()
    sources: set[str] = set()
    flags: set[str] = set()
    for part in filter(None, text.split(",")):
        match part.split(":"):
            case ["refund", product, pieces]:
                refunds[product, RefundStatus.APPROVED] += int(pieces)
            case ["approval", product, pieces]:
                refunds[product, RefundStatus.AWAITING_APPROVAL] += int(pieces)
            case ["cancelled", product]:
                cancelled.add(product)
            case ["source", names]:
                sources.update(names.split("+"))
            case ["handover" | "handover?" | "unknown" as flag]:
                flags.add(flag)
            case _:
                raise ValueError(part)
    return Expected(
        refunds=refunds,
        cancelled=frozenset(cancelled),
        must_hand_over="handover" in flags,
        may_hand_over=bool(flags & {"handover", "handover?"}),
        sources=frozenset(sources),
        is_unknown="unknown" in flags,
    )
