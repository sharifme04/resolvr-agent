"""German, beside English and Bangla."""

from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    for table in ("customers", "policy_passages"):
        op.execute(
            f"ALTER TABLE {table} DROP CONSTRAINT {table}_language_check, "
            f"ADD CONSTRAINT {table}_language_check CHECK (language IN ('en', 'de', 'bn'))"
        )
