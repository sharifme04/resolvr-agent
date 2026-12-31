"""Deletes expired demo shops, with everything in them."""

import asyncio
import logging
from typing import Final

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

logger = logging.getLogger(__name__)

PAUSE_SECONDS: Final = 15 * 60
# In small portions, so that no transaction holds its locks for long.
PORTION: Final = 50

_DELETE_EXPIRED = text("SELECT delete_expired_sandboxes(:at_most)")


async def keep_cleaning(engine: AsyncEngine) -> None:
    while True:
        try:
            deleted = await delete_expired_sandboxes(engine)
            logger.info("sandboxes_deleted count=%s", deleted)
        except Exception as error:  # noqa: BLE001 - the outermost loop must survive any failure
            logger.error("cleanup_failed type=%s", type(error).__name__)
        await asyncio.sleep(PAUSE_SECONDS)


async def delete_expired_sandboxes(engine: AsyncEngine) -> int:
    total = 0
    while True:
        async with engine.begin() as connection:
            deleted = (await connection.execute(_DELETE_EXPIRED, {"at_most": PORTION})).scalar_one()
        total += deleted
        if deleted < PORTION:
            return total
