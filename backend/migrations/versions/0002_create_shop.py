"""Sandboxes, and the shop inside each one: customers, orders and order lines."""

from alembic import op

revision = "0002"
down_revision = "0001"

TENANT_TABLES = ("customers", "orders", "order_lines")

CREATE_SANDBOXES = """
CREATE TABLE sandboxes (
    id uuid PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    messages_used integer NOT NULL DEFAULT 0 CHECK (messages_used >= 0),
    session_token_hash bytea NOT NULL UNIQUE,
    CHECK (expires_at > created_at)
)
"""

# Empty when no sandbox was chosen, so every policy then matches nothing.
CREATE_CURRENT_SANDBOX = """
CREATE FUNCTION current_sandbox_id() RETURNS uuid LANGUAGE sql STABLE
RETURN nullif(current_setting('resolvr.sandbox_id', true), '')::uuid
"""

# Foreign keys include the sandbox: PostgreSQL checks them without row-level
# security, so a plain id could point into another sandbox (BR-15).
CREATE_CUSTOMERS = """
CREATE TABLE customers (
    id uuid PRIMARY KEY,
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    name text NOT NULL CHECK (name <> ''),
    language text NOT NULL CHECK (language IN ('en', 'bn')),
    UNIQUE (sandbox_id, id)
)
"""

CREATE_ORDERS = """
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    customer_id uuid NOT NULL,
    number text NOT NULL,
    status text NOT NULL CHECK (status IN ('placed', 'shipped', 'delivered', 'cancelled')),
    currency char(3) NOT NULL,
    paid_minor bigint NOT NULL CHECK (paid_minor >= 0),
    placed_at timestamptz NOT NULL,
    delivered_at timestamptz,
    UNIQUE (sandbox_id, id),
    UNIQUE (sandbox_id, number),
    FOREIGN KEY (sandbox_id, customer_id) REFERENCES customers (sandbox_id, id)
        ON DELETE CASCADE,
    CHECK ((status = 'delivered') = (delivered_at IS NOT NULL)),
    CHECK (delivered_at >= placed_at)
)
"""

CREATE_ORDER_LINES = """
CREATE TABLE order_lines (
    id uuid PRIMARY KEY,
    sandbox_id uuid NOT NULL REFERENCES sandboxes ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    order_id uuid NOT NULL,
    position smallint NOT NULL CHECK (position > 0),
    title text NOT NULL CHECK (title <> ''),
    quantity integer NOT NULL CHECK (quantity > 0),
    paid_minor bigint NOT NULL CHECK (paid_minor >= 0),
    UNIQUE (sandbox_id, id),
    UNIQUE (sandbox_id, order_id, position),
    FOREIGN KEY (sandbox_id, order_id) REFERENCES orders (sandbox_id, id) ON DELETE CASCADE
)
"""


def upgrade() -> None:
    op.execute(CREATE_SANDBOXES)
    op.execute("CREATE INDEX sandboxes_expires_at ON sandboxes (expires_at)")
    op.execute("GRANT SELECT, INSERT ON sandboxes TO resolvr_app")
    op.execute(CREATE_CURRENT_SANDBOX)
    op.execute(CREATE_CUSTOMERS)
    op.execute(CREATE_ORDERS)
    op.execute("CREATE INDEX orders_customer ON orders (sandbox_id, customer_id, placed_at)")
    op.execute(CREATE_ORDER_LINES)
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY own_sandbox ON {table} "
            "USING (sandbox_id = current_sandbox_id()) "
            "WITH CHECK (sandbox_id = current_sandbox_id())"
        )
        op.execute(f"GRANT SELECT, INSERT ON {table} TO resolvr_app")
