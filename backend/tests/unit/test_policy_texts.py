"""The sample policies are complete, and say what the code enforces."""

import re

from resolvr.demo.policy_texts import POLICY_FOLDER, read_policy_passages
from resolvr.domain.limits import REFUND_WINDOW
from resolvr.domain.shop import Language

BANGLA_DIGITS = {ord("0") + digit: ord("\u09e6") + digit for digit in range(10)}


def test_every_policy_passage_exists_once_in_every_language() -> None:
    passages = read_policy_passages()
    sources = {
        language: sorted(passage.source for passage in passages if passage.language is language)
        for language in Language
    }
    english = sources[Language.ENGLISH]
    assert len(set(english)) == len(english)
    assert all(found == english for found in sources.values())


def test_no_passage_is_lost_while_reading() -> None:
    headings = sum(
        len(re.findall(r"^## ", file.read_text(encoding="utf-8"), re.M))
        for file in POLICY_FOLDER.glob("*/*.md")
    )
    assert len(read_policy_passages()) == headings > 0


def test_br_05_the_policy_names_the_window_that_the_code_enforces() -> None:
    texts = {p.language: p.body for p in read_policy_passages() if p.source == "refunds/time-limit"}
    assert f"within {REFUND_WINDOW.days} days" in texts[Language.ENGLISH]
    assert f"innerhalb von {REFUND_WINDOW.days} Tagen" in texts[Language.GERMAN]
    bangla_days = str(REFUND_WINDOW.days).translate(BANGLA_DIGITS)
    assert f"{bangla_days} দিনের মধ্যে" in texts[Language.BANGLA]
