"""Loads the sample shop's policies into the database. Run after the migrations.

Run: `uv run python -m resolvr.load_policies`
"""

import asyncio
import logging

from resolvr.demo.policy_texts import read_policy_passages
from resolvr.infrastructure.database.engine import create_engine
from resolvr.infrastructure.database.policy_store import replace_policies
from resolvr.infrastructure.embeddings.e5_embedder import E5Embedder
from resolvr.settings import MigrationSettings

logger = logging.getLogger(__name__)


async def load_policies() -> None:
    # pyright cannot see that the environment supplies the required values.
    settings = MigrationSettings()  # pyright: ignore[reportCallIssue]
    engine = create_engine(settings.owner_database_url.get_secret_value())
    passages = read_policy_passages()
    await replace_policies(engine, E5Embedder(), passages)
    await engine.dispose()
    logger.info("policies_loaded count=%s", len(passages))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(load_policies())
