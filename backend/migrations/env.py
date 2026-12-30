"""Runs migrations as the role that owns the tables."""

from alembic import context
from sqlalchemy import create_engine, pool

from resolvr.settings import MigrationSettings


def run_migrations() -> None:
    # pyright cannot see that the environment supplies the required values.
    settings = MigrationSettings()  # pyright: ignore[reportCallIssue]
    engine = create_engine(settings.owner_database_url.get_secret_value(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
