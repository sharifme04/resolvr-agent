"""Measures the policy search on `questions.tsv` and writes `report.md`.

Run from `backend/`, after loading the policies: `uv run python -m evals.retrieval.measure`
"""

import asyncio
from collections import defaultdict
from pathlib import Path
from typing import Final

from resolvr.infrastructure.database.engine import create_engine
from resolvr.infrastructure.database.policy_store import PostgresPolicySearch
from resolvr.infrastructure.embeddings.e5_embedder import MODEL, REVISION, E5Embedder
from resolvr.settings import Settings

FOLDER: Final = Path(__file__).parent
LANGUAGES: Final = {"en": "English", "de": "German", "bn": "Bangla", "rm": "Romanized Bangla"}
CUTS: Final = (1, 3, 5)

INTRODUCTION: Final = f"""# Policy search

How often the right passage is among the first results, for questions as customers
write them. Model: `{MODEL}` at `{REVISION[:7]}`, 8-bit. In the product the agent
writes the search question itself, so these numbers are the harder case.

"""

# Measured once, on 2026-12-31, when the method was chosen. Not repeated by this script.
COMPARISON: Final = """
## Why vectors only

The same questions with other methods, right passage among the first 5:

| Method | English | German | Bangla | Romanized Bangla | All |
|---|---|---|---|---|---|
| Vectors, 8-bit model (chosen) | 16/18 | 10/12 | 11/12 | 6/12 | 43/54 |
| Vectors, full-size model | 17/18 | 10/12 | 11/12 | 7/12 | 45/54 |
| Vectors and full-text together | 14/18 | 10/12 | 10/12 | 9/12 | 43/54 |
| PostgreSQL full-text | 11/18 | 10/12 | 9/12 | 8/12 | 38/54 |

Adding full-text changed nothing overall, so the simpler method won. The full-size
model is four times larger for 2 more hits, which 54 questions cannot tell from
chance. Romanized Bangla is the weak spot: the agent therefore asks its search
question in English, German or Bangla script.
"""


async def measure() -> str:
    # pyright cannot see that the environment supplies the required values.
    settings = Settings()  # pyright: ignore[reportCallIssue]
    engine = create_engine(settings.database_url.get_secret_value())
    search = PostgresPolicySearch(engine, E5Embedder())
    ranks: defaultdict[str, list[int | None]] = defaultdict(list)
    for line in (FOLDER / "questions.tsv").read_text(encoding="utf-8").splitlines():
        language, expected, question = line.split("\t")
        sources = [passage.source for passage in await search.search(question)]
        ranks[language].append(sources.index(expected) + 1 if expected in sources else None)
    await engine.dispose()
    return _table(ranks)


def _table(ranks: dict[str, list[int | None]]) -> str:
    rows = [(LANGUAGES[language], found) for language, found in ranks.items()]
    rows.append(("**All**", [rank for found in ranks.values() for rank in found]))
    lines = ["| Language | First | First 3 | First 5 |", "|---|---|---|---|"]
    for name, found in rows:
        cells = [
            f"{sum(rank is not None and rank <= cut for rank in found)}/{len(found)}"
            for cut in CUTS
        ]
        lines.append(f"| {name} | {' | '.join(cells)} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    (FOLDER / "report.md").write_text(INTRODUCTION + asyncio.run(measure()) + COMPARISON)
