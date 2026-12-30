"""Conversations, their messages, and what the agent did in them."""

from alembic import op

revision = "0006"
down_revision = "0005"

TENANT_TABLES = ("conversations", "messages", "agent_runs", "run_steps", "transcript_entries")

CREATE_CONVERSATIONS = """
CREATE TABLE conversations (
    id uuid PRIMARY KEY,
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    customer_id uuid NOT NULL,
    language text NOT NULL CHECK (language IN ('en', 'de', 'bn')),
    status text NOT NULL DEFAULT 'with_agent'
        CHECK (status IN ('with_agent', 'with_staff', 'closed')),
    read_up_to bigint NOT NULL DEFAULT 0,
    handover_reason text,
    handover_summary text,
    UNIQUE (sandbox_id, id),
    FOREIGN KEY (sandbox_id, customer_id) REFERENCES customers (sandbox_id, id)
        ON DELETE CASCADE
)
"""

CREATE_AGENT_RUNS = """
CREATE TABLE agent_runs (
    id uuid PRIMARY KEY,
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    conversation_id uuid NOT NULL,
    status text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'succeeded', 'handed_over', 'failed')),
    outcome text,
    model text,
    prompt_version text,
    started_at timestamptz,
    finished_at timestamptz,
    UNIQUE (sandbox_id, id),
    FOREIGN KEY (sandbox_id, conversation_id) REFERENCES conversations (sandbox_id, id)
        ON DELETE CASCADE
)
"""

CREATE_MESSAGES = """
CREATE TABLE messages (
    id uuid PRIMARY KEY,
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    sequence bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    conversation_id uuid NOT NULL,
    run_id uuid,
    author text NOT NULL CHECK (author IN ('customer', 'agent', 'staff', 'system')),
    body text NOT NULL CHECK (body <> ''),
    sources text[] NOT NULL DEFAULT '{}',
    FOREIGN KEY (sandbox_id, conversation_id) REFERENCES conversations (sandbox_id, id)
        ON DELETE CASCADE,
    FOREIGN KEY (sandbox_id, run_id) REFERENCES agent_runs (sandbox_id, id) ON DELETE CASCADE
)
"""

CREATE_RUN_STEPS = """
CREATE TABLE run_steps (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    sequence bigint GENERATED ALWAYS AS IDENTITY,
    run_id uuid NOT NULL,
    kind text NOT NULL CHECK (kind IN ('model', 'tool')),
    tool_name text,
    outcome text NOT NULL,
    duration_ms integer NOT NULL CHECK (duration_ms >= 0),
    input_tokens integer NOT NULL DEFAULT 0,
    cached_tokens integer NOT NULL DEFAULT 0,
    output_tokens integer NOT NULL DEFAULT 0,
    cost_usd numeric(12, 6) NOT NULL DEFAULT 0,
    FOREIGN KEY (sandbox_id, run_id) REFERENCES agent_runs (sandbox_id, id) ON DELETE CASCADE,
    CHECK ((kind = 'tool') = (tool_name IS NOT NULL))
)
"""

# `json`, not `jsonb`: the model checks that its own words come back unchanged, and
# `jsonb` reorders keys.
CREATE_TRANSCRIPT_ENTRIES = """
CREATE TABLE transcript_entries (
    conversation_id uuid NOT NULL,
    position integer NOT NULL CHECK (position >= 0),
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    role text NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content json NOT NULL,
    PRIMARY KEY (conversation_id, position),
    FOREIGN KEY (sandbox_id, conversation_id) REFERENCES conversations (sandbox_id, id)
        ON DELETE CASCADE
)
"""

INDEXES = (
    "CREATE INDEX conversations_inbox ON conversations (sandbox_id, status, created_at)",
    "CREATE INDEX messages_conversation ON messages (sandbox_id, conversation_id, sequence)",
    # At most one unfinished run for each conversation.
    "CREATE UNIQUE INDEX agent_runs_one_active ON agent_runs (conversation_id) "
    "WHERE status IN ('queued', 'running')",
    "CREATE INDEX agent_runs_conversation ON agent_runs (sandbox_id, conversation_id)",
    "CREATE INDEX run_steps_run ON run_steps (sandbox_id, run_id, sequence)",
)

GRANTS = (
    "GRANT SELECT, INSERT, UPDATE (status, read_up_to, handover_reason, handover_summary) "
    "ON conversations TO resolvr_app",
    "GRANT SELECT, INSERT, UPDATE (status, outcome, model, prompt_version, started_at, "
    "finished_at) ON agent_runs TO resolvr_app",
    "GRANT SELECT, INSERT ON messages, run_steps, transcript_entries TO resolvr_app",
    "GRANT UPDATE (messages_used) ON sandboxes TO resolvr_app",
)


def upgrade() -> None:
    for create_table in (
        CREATE_CONVERSATIONS,
        CREATE_AGENT_RUNS,
        CREATE_MESSAGES,
        CREATE_RUN_STEPS,
        CREATE_TRANSCRIPT_ENTRIES,
    ):
        op.execute(create_table)
    # So that the customer hears about a refund where they asked for it.
    op.execute(
        "ALTER TABLE refunds ADD COLUMN conversation_id uuid, "
        "ADD FOREIGN KEY (sandbox_id, conversation_id) REFERENCES conversations (sandbox_id, id) "
        "ON DELETE CASCADE"
    )
    for index in INDEXES:
        op.execute(index)
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY own_sandbox ON {table} "
            "USING (sandbox_id = current_sandbox_id()) "
            "WITH CHECK (sandbox_id = current_sandbox_id())"
        )
    for grant in GRANTS:
        op.execute(grant)
