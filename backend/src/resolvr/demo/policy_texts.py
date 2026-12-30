"""Reads the sample shop's policies from Markdown.

A file is one policy: a title, then passages that start with `## Heading {#name}`.
"""

import re
from pathlib import Path
from typing import Final

from resolvr.domain.policy import PolicyPassage
from resolvr.domain.shop import Language

POLICY_FOLDER: Final = Path(__file__).parent / "policies"
_PASSAGE: Final = re.compile(r"^## (?P<heading>.+) \{#(?P<name>[a-z-]+)\}\n(?P<body>.+)$", re.M)


def read_policy_passages() -> list[PolicyPassage]:
    return [
        passage
        for language in Language
        for file in sorted((POLICY_FOLDER / language).glob("*.md"))
        for passage in _passages(file, language)
    ]


def _passages(file: Path, language: Language) -> list[PolicyPassage]:
    text = file.read_text(encoding="utf-8")
    title = text.splitlines()[0].removeprefix("# ")
    return [
        PolicyPassage(
            source=f"{file.stem}/{found['name']}",
            language=language,
            title=title,
            heading=found["heading"],
            body=found["body"],
        )
        for found in _PASSAGE.finditer(text)
    ]
