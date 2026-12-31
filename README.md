# resolvr-agent

[![check](https://github.com/sharifme04/resolvr-agent/actions/workflows/check.yaml/badge.svg)](https://github.com/sharifme04/resolvr-agent/actions/workflows/check.yaml)

An AI customer support agent for an online shop. It resolves tickets with real
actions (order lookup, refunds, cancellations), asks a person to approve the
risky ones, and has its safety limits enforced in code and tested.

**Status:** everything is built and tested with a stand-in for the model. Two things are
still open: how well the agent decides with a real model
([100 cases](backend/evals/agent/cases.txt) are ready to be measured), and a public demo.

![A customer's chat, and beside it the refund that waits for approval and the agent's steps](docs/images/chat.png)

*The chat with the approval queue and the agent's steps beside it, here with the test model.*

## What it shows

- **Real actions inside hard limits.** The model names an order line and a quantity. The
  server computes the amount and decides whether a person must approve. No prompt can
  change that.
- **People in charge.** Large refunds wait for approval. When a person takes a chat over,
  the agent stops, even in the middle of its work.
- **Safe after a crash.** Every step is stored before the next one starts. An interrupted
  run continues, and a refund is never paid twice.
- **Decisions that can be measured.** 100 cases in English, German, Bangla and romanized
  Bangla, graded by what really changed in the database.
- **Bounded cost.** Each run and each day has a spending limit, enforced in code.
- **Every step visible.** Staff see each model and tool call with its result, time and cost.

```mermaid
flowchart LR
  customer[Customer chat] --> api[API]
  staff[Staff inbox and approvals] --> api
  api --> db[(PostgreSQL)]
  db --> worker[Worker]
  worker --> agent[Agent loop]
  agent <--> claude[Claude]
  agent --> tools[Tools] --> rules[Rules in code] --> db
```

**Built with** Python, FastAPI and PostgreSQL with pgvector; TypeScript, React and
Next.js; the Claude API.

- [Architecture plan](docs/ARCHITECTURE_PLAN.md): what is built, and why
- [Engineering guidelines](docs/ENGINEERING_GUIDELINES.md): how the code is written
- [Deployment](docs/DEPLOYMENT.md): running it on a server, backups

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

## Measure the agent

```bash
cd backend
uv run python -m evals.agent.measure --model claude-haiku-5-5 --max-cost 2
```

This plays the 100 cases with the real model. It shows an estimate and asks before it
spends money, and stops at `--max-cost`.

## What a real shop would still need

The visitor of the demo plays both the customer and the staff. A real shop needs customer
sign-in, staff accounts with roles and a second factor, a real payment provider, and
backups on another machine.

## Licence

[MIT](LICENSE)
