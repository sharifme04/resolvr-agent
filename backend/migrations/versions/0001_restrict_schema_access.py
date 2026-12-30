"""Only the app role may use the schema, and it may not create anything in it."""

from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA public TO resolvr_app")
