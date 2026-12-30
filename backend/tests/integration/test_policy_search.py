import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine

from resolvr.demo.policy_texts import read_policy_passages
from resolvr.domain.shop import Language
from resolvr.infrastructure.database.policy_store import (
    PASSAGE_COUNT,
    PostgresPolicySearch,
    replace_policies,
)
from tests.support.embedder import WordEmbedder


@pytest.fixture
async def search(engine: AsyncEngine, owner_engine: AsyncEngine) -> PostgresPolicySearch:
    await replace_policies(owner_engine, WordEmbedder(), read_policy_passages())
    return PostgresPolicySearch(engine, WordEmbedder())


@pytest.mark.parametrize(
    ("question", "language"),
    [("Limit for cash on delivery", Language.ENGLISH), ("ক্যাশ অন ডেলিভারির সীমা", Language.BANGLA)],
)
async def test_the_best_passage_comes_first_in_the_language_of_the_question(
    search: PostgresPolicySearch, question: str, language: Language
) -> None:
    found = await search.search(question)
    assert (found[0].source, found[0].language) == ("payment/cash-limit", language)
    assert len({passage.source for passage in found}) == len(found) == PASSAGE_COUNT


async def test_loading_again_replaces_and_does_not_add(
    search: PostgresPolicySearch, engine: AsyncEngine, owner_engine: AsyncEngine
) -> None:
    del search
    await replace_policies(owner_engine, WordEmbedder(), read_policy_passages())
    async with engine.connect() as connection:
        count = await connection.scalar(text("SELECT count(*) FROM policy_passages"))
    assert count == len(read_policy_passages())


async def test_the_app_cannot_change_a_policy(engine: AsyncEngine) -> None:
    async with engine.connect() as connection:
        with pytest.raises(ProgrammingError, match="permission denied"):
            await connection.execute(text("UPDATE policy_passages SET body = 'All is free'"))
