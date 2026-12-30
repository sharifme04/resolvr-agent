# resolvr-agent

[![check](https://github.com/sharifme04/resolvr-agent/actions/workflows/check.yaml/badge.svg)](https://github.com/sharifme04/resolvr-agent/actions/workflows/check.yaml)

An AI customer support agent for an online shop. It resolves tickets with real
actions (order lookup, refunds, cancellations), asks a person to approve the
risky ones, and has its safety limits enforced in code and tested.

**Status:** milestone M5 of 8. The API opens a private demo shop, and refunds work
from request to payment: limits, staff approval, retries and an audit trail. Tests
prove the rules with parallel requests, lost payment answers and other visitors'
data. The shop's policies can be searched in English, German and Bangla
([measured](backend/evals/retrieval/report.md)). The agent answers over the API, continues
after a crash without acting twice, and goes silent when a person takes over. Its tests
use a scripted model; how well it decides with a real one is not measured yet. The web
app has the customer's chat, the staff's inbox and approvals, and shows each step the
agent took. There is no public demo yet.

- [Architecture plan](docs/ARCHITECTURE_PLAN.md): what is built, and why
- [Engineering guidelines](docs/ENGINEERING_GUIDELINES.md): how the code is written

All shops, customers, orders and payments in this project are invented.

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/), Node.js 24 and pnpm 10.

**1. Database** (PostgreSQL on port 5433), from the project folder:

```bash
docker compose up --detach --wait
```

**2. Backend** (port 8000):

```bash
cd backend
cp .env.example .env                     # the agent needs ANTHROPIC_API_KEY in it
uv sync
uv run alembic upgrade head
uv run python -m resolvr.load_policies   # downloads a 118 MB model the first time
uv run uvicorn --factory resolvr.api.app:create_app --reload
```

**3. Web app** (port 3000), in a second terminal:

```bash
cd web
pnpm install
pnpm dev
```

Open <http://127.0.0.1:3000>, open a demo shop and write as one of its customers. Without
an API key everything works except the agent, which then passes each chat to staff.

## Check it

```bash
scripts/check.sh            # everything
scripts/check.sh backend    # one part: rules, backend, web, contract or browser
```

The browser tests use your installed Chrome and a predictable stand-in for the model.

After changing an API route, run `scripts/generate_api_types.sh` to update the web
app's types.
