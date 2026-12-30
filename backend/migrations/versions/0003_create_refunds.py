"""Refunds, staff approvals, the audit trail and background jobs."""

from alembic import op

revision = "0003"
down_revision = "0002"

TENANT_TABLES = ("refunds", "refund_lines", "approvals", "audit_events", "outbox_jobs")

CREATE_REFUNDS = """
CREATE TABLE refunds (
    id uuid PRIMARY KEY,
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    customer_id uuid NOT NULL,
    order_id uuid NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor > 0),
    currency char(3) NOT NULL,
    reason text NOT NULL CHECK (length(reason) BETWEEN 1 AND 500),
    status text NOT NULL CHECK (status IN
        ('awaiting_approval', 'approved', 'rejected', 'sending', 'paid', 'failed')),
    is_automatic boolean NOT NULL,
    idempotency_key text NOT NULL,
    UNIQUE (sandbox_id, id),
    UNIQUE (sandbox_id, idempotency_key),
    FOREIGN KEY (sandbox_id, customer_id) REFERENCES customers (sandbox_id, id)
        ON DELETE CASCADE,
    FOREIGN KEY (sandbox_id, order_id) REFERENCES orders (sandbox_id, id) ON DELETE CASCADE,
    CHECK (NOT (is_automatic AND status IN ('awaiting_approval', 'rejected')))
)
"""

CREATE_REFUND_LINES = """
CREATE TABLE refund_lines (
    refund_id uuid NOT NULL,
    order_line_id uuid NOT NULL,
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    quantity integer NOT NULL CHECK (quantity > 0),
    amount_minor bigint NOT NULL CHECK (amount_minor >= 0),
    PRIMARY KEY (refund_id, order_line_id),
    FOREIGN KEY (sandbox_id, refund_id) REFERENCES refunds (sandbox_id, id) ON DELETE CASCADE,
    FOREIGN KEY (sandbox_id, order_line_id) REFERENCES order_lines (sandbox_id, id)
        ON DELETE CASCADE
)
"""

CREATE_APPROVALS = """
CREATE TABLE approvals (
    id uuid PRIMARY KEY,
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    refund_id uuid NOT NULL UNIQUE,
    cause text NOT NULL CHECK (cause IN ('above_auto_limit', 'above_30_day_limit')),
    decision text CHECK (decision IN ('approve', 'reject')),
    decided_by text,
    decided_at timestamptz,
    note text NOT NULL DEFAULT '' CHECK (length(note) <= 500),
    FOREIGN KEY (sandbox_id, refund_id) REFERENCES refunds (sandbox_id, id) ON DELETE CASCADE,
    CHECK ((decision IS NULL) = (decided_at IS NULL)),
    CHECK ((decision IS NULL) = (decided_by IS NULL))
)
"""

CREATE_AUDIT_EVENTS = """
CREATE TABLE audit_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    actor_kind text NOT NULL CHECK (actor_kind IN ('agent', 'staff', 'system')),
    actor_id text NOT NULL,
    action text NOT NULL,
    object_id uuid NOT NULL,
    run_id uuid
)
"""

CREATE_OUTBOX_JOBS = """
CREATE TABLE outbox_jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    kind text NOT NULL,
    payload jsonb NOT NULL,
    run_after timestamptz NOT NULL DEFAULT now(),
    attempts integer NOT NULL DEFAULT 0,
    finished_at timestamptz
)
"""

# The one place that looks across sandboxes: it hands out the next due job. Moving
# `run_after` forward is the lease, so a job whose worker died comes back by itself.
CREATE_CLAIM_FUNCTION = """
CREATE FUNCTION claim_outbox_job(lease interval)
RETURNS SETOF outbox_jobs
LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
    UPDATE outbox_jobs SET run_after = now() + lease, attempts = attempts + 1
    WHERE id = (
        SELECT id FROM outbox_jobs
        WHERE finished_at IS NULL AND run_after <= now()
        ORDER BY run_after LIMIT 1
        FOR UPDATE SKIP LOCKED
    )
    RETURNING *
$$
"""

# Stands in for the payment company's own records, so it belongs to no sandbox.
CREATE_PROVIDER_PAYMENTS = """
CREATE TABLE fake_provider_payments (
    idempotency_key text PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    amount_minor bigint NOT NULL,
    currency char(3) NOT NULL
)
"""

GRANTS = (
    "GRANT UPDATE (status) ON orders TO resolvr_app",
    "GRANT SELECT, INSERT, UPDATE (status) ON refunds TO resolvr_app",
    "GRANT SELECT, INSERT ON refund_lines, audit_events TO resolvr_app",
    "GRANT SELECT, INSERT, UPDATE (decision, decided_by, decided_at, note) ON approvals "
    "TO resolvr_app",
    "GRANT SELECT, INSERT, UPDATE (run_after, finished_at) ON outbox_jobs TO resolvr_app",
    "GRANT SELECT, INSERT ON fake_provider_payments TO resolvr_app",
    "REVOKE ALL ON FUNCTION claim_outbox_job FROM PUBLIC",
    "GRANT EXECUTE ON FUNCTION claim_outbox_job TO resolvr_app",
)


def upgrade() -> None:
    op.execute(CREATE_REFUNDS)
    op.execute("CREATE INDEX refunds_order ON refunds (sandbox_id, order_id)")
    op.execute("CREATE INDEX refunds_customer ON refunds (sandbox_id, customer_id, created_at)")
    op.execute(CREATE_REFUND_LINES)
    op.execute("CREATE INDEX refund_lines_order_line ON refund_lines (sandbox_id, order_line_id)")
    op.execute(CREATE_APPROVALS)
    op.execute("CREATE INDEX approvals_open ON approvals (sandbox_id, created_at)")
    op.execute(CREATE_AUDIT_EVENTS)
    op.execute("CREATE INDEX audit_events_object ON audit_events (sandbox_id, object_id)")
    op.execute(CREATE_OUTBOX_JOBS)
    op.execute("CREATE INDEX outbox_jobs_due ON outbox_jobs (run_after) WHERE finished_at IS NULL")
    op.execute(CREATE_PROVIDER_PAYMENTS)
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY own_sandbox ON {table} "
            "USING (sandbox_id = current_sandbox_id()) "
            "WITH CHECK (sandbox_id = current_sandbox_id())"
        )
    op.execute(CREATE_CLAIM_FUNCTION)
    for grant in GRANTS:
        op.execute(grant)
