"""The shop's policy texts, with a vector for each passage.

Every sandbox reads the same policies and none can change them, so they belong to
no sandbox. A few dozen rows need no vector index: a full scan is exact and fast.
"""

from alembic import op

revision = "0004"
down_revision = "0003"

CREATE_POLICY_PASSAGES = """
CREATE TABLE policy_passages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    source text NOT NULL,
    language text NOT NULL CHECK (language IN ('en', 'bn')),
    title text NOT NULL,
    heading text NOT NULL,
    body text NOT NULL,
    embedding vector(384) NOT NULL,
    UNIQUE (source, language)
)
"""


def upgrade() -> None:
    op.execute(CREATE_POLICY_PASSAGES)
    op.execute("GRANT SELECT ON policy_passages TO resolvr_app")
