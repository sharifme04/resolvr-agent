import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine


async def test_app_role_cannot_create_tables(engine: AsyncEngine) -> None:
    async with engine.connect() as connection:
        with pytest.raises(ProgrammingError, match="permission denied for schema public"):
            await connection.execute(text("CREATE TABLE forbidden (id int)"))


async def test_app_role_cannot_bypass_row_level_security(engine: AsyncEngine) -> None:
    query = text("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")
    async with engine.connect() as connection:
        assert await connection.scalar(query) is False


async def test_vector_search_is_available(engine: AsyncEngine) -> None:
    async with engine.connect() as connection:
        distance = await connection.scalar(text("SELECT '[1,0]'::vector <-> '[1,2]'::vector"))
    assert distance == 2
