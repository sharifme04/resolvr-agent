"""The daily spend, and deleting expired sandboxes."""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

# Belongs to no sandbox: the cap is for everyone together, and it must outlive them.
CREATE_DAILY_SPEND = """
CREATE TABLE daily_spend (
    day date PRIMARY KEY,
    cost_usd numeric(12, 6) NOT NULL CHECK (cost_usd >= 0)
)
"""

# The app may not delete anything itself. This function can only delete what has expired.
# The invented payments have no sandbox, so they go by age: no retry comes that late.
CREATE_CLEANUP = """
CREATE FUNCTION delete_expired_sandboxes(at_most integer) RETURNS integer
LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
    DELETE FROM fake_provider_payments WHERE created_at < now() - interval '2 days';
    WITH deleted AS (
        DELETE FROM sandboxes WHERE id IN (
            SELECT id FROM sandboxes WHERE expires_at <= now()
            ORDER BY expires_at LIMIT at_most FOR UPDATE SKIP LOCKED
        )
        RETURNING id
    )
    SELECT count(*)::integer FROM deleted
$$
"""


def upgrade() -> None:
    op.execute(CREATE_DAILY_SPEND)
    op.execute("GRANT SELECT, INSERT, UPDATE ON daily_spend TO resolvr_app")
    op.execute("CREATE INDEX sandboxes_expiry ON sandboxes (expires_at)")
    op.execute(CREATE_CLEANUP)
    op.execute("REVOKE ALL ON FUNCTION delete_expired_sandboxes FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION delete_expired_sandboxes TO resolvr_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION delete_expired_sandboxes")
    op.execute("DROP INDEX sandboxes_expiry")
    op.execute("DROP TABLE daily_spend")
