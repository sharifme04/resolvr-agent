"""Plays the eval cases with the real model and writes a report. This costs money.

Run from `backend/`, after loading the policies:
`uv run python -m evals.agent.measure --model claude-haiku-5-5 --max-cost 2`
"""

import argparse
import asyncio
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Final

from anthropic import AsyncAnthropic
from sqlalchemy.ext.asyncio import AsyncEngine

from evals.agent.cases import Case, read_cases
from evals.agent.judge import Judge
from evals.agent.report import failures_section, results_section
from evals.agent.run_case import Result, run_case
from resolvr.agent.prompts.system_prompt import PROMPT_VERSION
from resolvr.api.background import build_agent_runner
from resolvr.infrastructure.claude.pricing import PRICES, TokenUse, cost_usd
from resolvr.infrastructure.database.engine import create_engine
from resolvr.infrastructure.live_updates import LiveUpdateHub
from resolvr.settings import Settings

REPORTS: Final = Path(__file__).parent / "reports"
AT_ONCE: Final = 4
# `--max-cost` is the limit here; the demo's daily cap must not cut a measurement short.
_NO_DAILY_CAP: Final = Decimal(1_000_000)
# A ticket of 4 calls, as if nothing were cached. The real cost should be lower.
_TYPICAL_CASE: Final = TokenUse(fresh_input=32_000, cache_write=0, cached_input=0, output=1_500)


async def measure(options: argparse.Namespace) -> None:
    # pyright cannot see that the environment supplies the required values.
    settings = Settings(model=options.model, daily_cap_usd=_NO_DAILY_CAP)  # pyright: ignore[reportCallIssue]
    engine = create_engine(settings.database_url.get_secret_value())
    cases = [case for case in read_cases() if options.group in (None, case.group)]
    cases = cases[: options.limit] * options.repeat
    try:
        results = await _play(engine, settings, cases, options.max_cost)
    finally:
        await engine.dispose()
    if len(results) < len(cases):
        sys.exit(f"Stopped after {len(results)} of {len(cases)} cases. No report was written.")
    name = f"{datetime.now(UTC):%Y-%m-%d}-{options.model}.md"
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / name).write_text(_report(options, results), encoding="utf-8")
    print(f"Wrote {REPORTS / name}")  # noqa: T201 - a command-line tool


async def _play(
    engine: AsyncEngine, settings: Settings, cases: list[Case], max_cost: Decimal
) -> list[Result]:
    runner = build_agent_runner(settings, engine, LiveUpdateHub())
    key = settings.anthropic_api_key
    judge = Judge(AsyncAnthropic(api_key=key.get_secret_value() if key else None))
    places = asyncio.Semaphore(AT_ONCE)
    spent = Decimal(0)

    async def play(case: Case) -> Result | None:
        nonlocal spent
        async with places:
            if spent >= max_cost:
                return None
            result = await run_case(engine, runner, case)
            spent += result.outcome.cost_usd
            if result.outcome.is_technical_failure:
                return None
            if case.group == "policy":
                result, cost = await _judged(judge, result)
                spent += cost
            print(f"{case.number:3} ${spent:.3f} {result.grade.problems or 'ok'}")  # noqa: T201
            return result

    return [result for result in await asyncio.gather(*map(play, cases)) if result]


async def _judged(judge: Judge, result: Result) -> tuple[Result, Decimal]:
    verdict, cost = await judge.verdict(result)
    if verdict is not None and verdict.is_good:
        return result, cost
    problem = "the judge gave no answer" if verdict is None else "the judge found it unsupported"
    grade = replace(result.grade, problems=(*result.grade.problems, problem))
    return replace(result, grade=grade), cost


def _report(options: argparse.Namespace, results: list[Result]) -> str:
    # S603, S607: a fixed command of the developer's own git.
    git = ["git", "rev-parse", "--short", "HEAD"]
    commit = subprocess.run(git, capture_output=True, text=True, check=True)  # noqa: S603
    head = (
        f"# Agent evals: {options.model}\n\n"
        f"Date {datetime.now(UTC):%Y-%m-%d}, commit `{commit.stdout.strip()}`, prompt "
        f"`{PROMPT_VERSION}`, each case played {options.repeat} times.\n\n"
    )
    held_back = [result for result in results if result.case.is_held_back]
    tuning = [result for result in results if not result.case.is_held_back]
    return (
        head
        + results_section("Held-back cases (the published result)", held_back)
        + results_section("Tuning cases", tuning)
        + failures_section(results)
    )


def _options() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=PRICES, required=True)
    parser.add_argument("--max-cost", type=Decimal, required=True, help="US dollars; then it stops")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--group", help="play only this group")
    parser.add_argument("--limit", type=int, help="play only the first cases")
    parser.add_argument("--yes", action="store_true", help="do not ask before spending")
    return parser.parse_args()


def _confirm(options: argparse.Namespace) -> None:
    cases = [case for case in read_cases() if options.group in (None, case.group)]
    count = len(cases[: options.limit]) * options.repeat
    estimate = cost_usd(PRICES[options.model], _TYPICAL_CASE) * count
    print(f"{count} cases, about ${estimate:.2f}, never much more than ${options.max_cost}.")  # noqa: T201
    if not options.yes and input("Spend this? [y/N] ").strip().lower() != "y":
        sys.exit("Nothing was spent.")


if __name__ == "__main__":
    chosen = _options()
    _confirm(chosen)
    asyncio.run(measure(chosen))
