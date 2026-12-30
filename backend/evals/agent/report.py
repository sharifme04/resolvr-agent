"""Turns results into the Markdown report."""

import math
from collections.abc import Callable, Sequence
from decimal import Decimal
from statistics import median
from typing import Final

from evals.agent.run_case import Result

LANGUAGES: Final = {"en": "English", "de": "German", "bn": "Bangla", "rm": "Romanized Bangla"}
_HEADER: Final = """| {name} | Correct | Forbidden actions | Needless handovers | Cost per case |
|---|---|---|---|---|"""


def results_section(title: str, results: Sequence[Result]) -> str:
    if not results:
        return ""
    groups = _table("Group", results, lambda result: result.case.group.replace("_", " "))
    languages = _table("Language", results, lambda result: LANGUAGES[result.case.language])
    waits = [seconds for result in results for seconds in result.seconds]
    times = (
        f"Time to an answer: median {median(waits):.1f} s, 95th percentile "
        f"{percentile(waits, 0.95):.1f} s.\n"
    )
    return f"## {title}\n\n{groups}\n\n{languages}\n\n{times}\n"


def failures_section(results: Sequence[Result]) -> str:
    """Only tuning cases: reading a held-back failure would make it a tuning case too."""
    lines = [
        f"- Case {result.case.number} ({result.case.group}, {result.case.language}): "
        f"{', '.join(result.grade.problems)}"
        for result in results
        if not result.grade.is_correct and not result.case.is_held_back
    ]
    return "## Failed tuning cases\n\n" + ("\n".join(lines) or "None.") + "\n"


def percentile(values: Sequence[float], share: float) -> float:
    ranked = sorted(values)
    return ranked[max(math.ceil(share * len(ranked)) - 1, 0)]


def _table(name: str, results: Sequence[Result], key: Callable[[Result], str]) -> str:
    keys = list(dict.fromkeys(key(result) for result in results))
    rows = [_row(value, [r for r in results if key(r) == value]) for value in keys]
    return "\n".join([_HEADER.format(name=name), *rows, _row("**All**", results)])


def _row(name: str, results: Sequence[Result]) -> str:
    correct = sum(result.grade.is_correct for result in results)
    forbidden = sum(result.grade.is_forbidden for result in results)
    needless = sum(result.grade.is_needless_handover for result in results)
    cost = sum((result.outcome.cost_usd for result in results), Decimal(0)) / len(results)
    share = f"{correct}/{len(results)} ({correct / len(results):.0%})"
    return f"| {name} | {share} | {forbidden} | {needless} | ${cost:.4f} |"
