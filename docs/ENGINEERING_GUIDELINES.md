# Engineering Guidelines

How code is written in this repository: Python backend, TypeScript web app.
`ARCHITECTURE_PLAN.md` says *what* to build. On a product question the plan wins;
on how to write code, this file wins.

`scripts/check.sh` enforces the mechanical rules, and CI runs the same script.

---

## 1. Workflow (every feature)

1. Read the requirement in the plan: rule ids, state machine, data model.
2. If something changed or is missing, update the plan first, in the same commit
   as the code.
3. Build the **smallest working solution** as one vertical slice: migration →
   domain rule and tests → queries → use case → route or tool and tests → screen.
4. Verify it: tests, `scripts/check.sh`, and the running app in light and dark
   and in every language.
5. Refactor while it is still small. Then start the next feature, never half of
   three at once.

## 2. Small files, simple structure

| Rule | Limit |
|---|---|
| A source file (Python, TypeScript, tests included) | **At most 150 to 250 lines, by kind of file** (table below). Generated files are excluded. |
| A function or component | ≤ 40 lines. Split a component into smaller components. |
| Nesting inside a function | At most 3 levels. Guard clauses and early returns. |
| Parameters | At most 4. More means a typed object. No boolean flag that switches behaviour: write two functions. |
| One file | One responsibility: one use case, one agent tool, one route group, one component. |
| A folder | Follows the plan's file map. No `misc`, `common`, `helpers` or `utils`. |
| New abstraction | Only when a second real caller needs it, or to keep an outside service behind a port (§7). |

The line limit depends on what the file does:

| Kind of file | Maximum lines |
|---|---|
| Domain rule, use case, agent tool, API route group, UI component | 150 |
| Agent loop, database queries, outside-service adapter, page, any other source file | 200 |
| Test, demo seed data | 250 |

These are maximums, not targets: a 60-line file is better than a 150-line one.
The limits are set per folder in one place, `scripts/check.sh`. They may be changed
there and here together, with the reason in the commit, but never above 250.

When a file nears its limit, split it by responsibility, never into `_2` files.
A test file is split by the rule it proves (`test_refund_limits.py`,
`test_refund_retries.py`).

## 3. Naming

- A name says what the thing **is** in the domain: `RefundPolicy`,
  `ApprovalQueue`, `refund_status.py`. No `Manager`, `Helper`, `Util` or `Handler`.
- Functions start with a verb: `request_refund`, `approve_refund`, `loadOrder`.
  Never `process`, `handle`, `do_work` or `run2`.
- A function that only computes a value is named for the value:
  `refundable_amount`, `days_since_delivery`.
- Booleans read as a yes/no question: `is_delivered`, `needs_approval`, `canCancel`.
- Whole words. Only widely known short forms (`id`, `url`, `http`, `db`, `llm`).
- One thing has one name in the database, Python, JSON and the UI code
  (`snake_case` in SQL, Python and JSON; `camelCase` for TypeScript variables).
  Use the plan's glossary.
- Python files and functions: `snake_case`. Python classes and TypeScript types
  and components: `PascalCase`. Web files: `kebab-case.tsx`.
- Do not name domain things `request`, `response`, `data`, `item` or `info`.

## 4. Code quality

- Business rules never live in routes, React components, agent tools or prompts.
  They live in `domain/`.
- Pure functions in the middle, I/O at the edges. Immutable by default:
  frozen dataclasses and `Final` in Python, `const` and `readonly` in TypeScript.
- Typed models at every boundary. No `Any` or `any` without a comment saying why.
- Every error is handled or reported. No empty `except` or `catch`, and no bare
  `except Exception` outside the outermost loop of a process.
- No magic numbers or strings: a named constant or a theme token.
- Comments say **why**, not what. A rule from the plan is cited by id (`BR-04`).
- No duplicated logic, dead code, commented-out code or debug prints.
- No `TODO` without a line in the plan's deferred list.
- A lint is silenced only with a comment saying why.
- A file reads top-down: public function first, the private ones it calls below.

## 5. Security and privacy

- **Secrets** live in the environment, never in git, logs or the browser.
  `.env` is ignored; `.env.example` is committed.
- **Logs** hold ids, codes, counts and timings. Never message text, names,
  addresses, emails, tokens or prompts.
- **Authorization on every object.** Reaching another customer's object gives
  `404`, not `403`. Hiding a button is not authorization.
- **Tenants are kept apart twice**: in code, and by PostgreSQL row-level security
  for a role that owns nothing. A test proves that a forgotten filter returns nothing.
- **The server decides** time, state, amounts and limits. Never the browser,
  and never the model.
- **Validate at the boundary**: length, range and format; size limits on bodies;
  rate limits on anything that costs money.
- **Money** is an integer in minor units plus a currency code. Never a float.
- **Time** is UTC (`timestamptz`); local time only in the UI.
- Never claim a protection the product does not have.

## 6. Agent rules

These apply to everything the language model touches.

- **The model proposes, code decides.** Every limit is enforced in `domain/`.
  Deleting the whole system prompt must not allow one forbidden action.
- **Text is untrusted**: customer messages, order notes, retrieved documents.
  None of it can grant a permission.
- **Identity never comes from the model.** The customer and tenant come from the
  session. No tool has a `customer_id` parameter.
- **Amounts never come from the model.** It names order lines; code computes money.
- **A tool is a thin adapter**: validate input → call one use case → return a
  short, typed result. One tool per file.
- **Tool input is validated** against its schema before use, even in strict mode.
- **Every tool that changes something is safe to repeat**, using the tool call id
  as its idempotency key.
- **Tool errors tell the model what to do next**, with a stable code. Never a
  stack trace or SQL.
- **Every run is bounded**: steps, tokens, money and time. Reaching a bound hands
  the conversation to a person.
- **The transcript is append-only.** Sent messages are never edited or reordered.
- **Prompts are code**: in their own files, versioned, reviewed, with the version
  recorded on each run.
- **A change to a prompt, tool or model needs an eval run**, and its numbers go in
  the commit or pull request.
- **Never publish a number that a committed eval report does not show.**

## 7. Backend (Python)

- Python 3.12, `uv` with a committed lock file, `ruff` for format and lint,
  `pyright` in strict mode, `pytest`.
- Ruff enforces argument count, statement count, complexity and no `print`.
- Layers, checked by `import-linter`:
  - `domain`: pure rules. Imports nothing from the other layers, no I/O.
  - `application`: use cases, and ports (`Protocol`) for outside services.
  - `infrastructure`: database, LLM, embeddings, payment provider.
  - `agent`: the loop, tools and prompts. Calls `application`.
  - `api`: routes. Parse → call one use case → map the result.
- Async throughout. No blocking call inside an async function.
- Every outside call has a timeout and a bounded retry. Do not add a retry on top
  of an SDK that already retries.
- Errors leave as RFC 9457 `application/problem+json` with a stable `code`.
- The process shuts down cleanly on SIGTERM.
- One modular monolith. No Redis, queue product or second service without a
  measured reason written in the plan.

### Database

- Every schema change is a new migration. One that has run anywhere is never edited.
- Migrations run as a deploy step with the owner role. The app connects as a role
  that owns nothing.
- Constraints live in the database too: `NOT NULL`, `CHECK`, `UNIQUE`, foreign keys.
- A multi-step state change is one transaction. "Only one may win" is one
  conditional `UPDATE … WHERE status = …` whose row count is checked.
- No network call inside an open transaction. Work that follows a commit goes
  through an outbox row written in that transaction.
- No N+1 queries. Every list is paged or capped.

### API

- Versioned base path (`/v1`), JSON, consistent list shape.
- Customer and staff responses are separate types, so private fields cannot leak.

## 8. Web (TypeScript)

- Next.js App Router, TypeScript `strict`, ESLint, Prettier, Vitest, Playwright.
- ESLint enforces file length, function length, depth, parameters and no `any`.
- API types are generated from the backend's OpenAPI file, never written by hand.
- Network calls only through `lib/api/`, never directly in a component.
- Server components by default; `"use client"` only where there is interaction.
- Feature folders hold a screen's components; `components/ui/` holds shared ones.
- Every screen that loads data has loading, empty, error and success states.
- A failed send never loses what the customer typed.
- Model output is rendered as text or safe Markdown, never as raw HTML.

## 9. Languages, theme and accessibility from day one

- English, German and Bangla from the first screen. Every string is a translation key, and
  a key missing from any language fails `check.sh`.
- Numbers, money and dates are formatted by `Intl` with the active locale.
- Light and dark themes. Colours, sizes, spacing and radii come only from tokens.
- The look is flat: hairline borders, small corners, no shadows, no pill shapes.
- WCAG AA contrast, full keyboard use, visible focus. New chat messages are
  announced to screen readers.
- A status is always a word or icon as well as a colour.
- A screen is done only after it was seen in both themes, every language and at
  phone width.

## 10. Dependencies

- A new dependency needs a reason in the commit message: maintained, licence fits,
  replaces more than a few lines. Versions are locked.
- No agent framework. The loop is small, and owning it is the point of the project.

## 11. Testing

| Level | What it proves | Model used |
|---|---|---|
| Unit | Domain rules: one test per allowed and per refused transition | none |
| Integration | Use cases, queries and RLS on a real PostgreSQL | none |
| Agent loop | Tools, retries, crashes, limits, hand-over | scripted fake |
| Browser | The main flows, end to end | scripted fake |
| Evals | Whether the agent decides well | real |

- Every business rule about money, privacy or "only one wins" has a test named
  after it (`test_br_04_...`).
- Every endpoint has a happy-path test and a test with another customer's object.
- Normal CI never calls a paid API. Evals are started on purpose.
- A bug fix comes with the test that would have caught it.

## 12. Git

- Small commits that each pass `scripts/check.sh`. One topic per commit.
- The message says what changed and why, in plain words.
- The main branch always runs. Never commit secrets, build output or personal data.

## 13. Working with an AI coding agent

- It reads both documents before its first change.
- One milestone at a time. It never invents tables, routes, tools, constants or
  error codes: the plan changes first.
- It asks the owner before adding infrastructure, a paid service, an unlisted
  dependency, or anything that deletes data.
- It reports files changed, how to run it, test results as they really were, and
  what is unfinished.
- The owner can explain every merged file. If not, it is simplified or documented first.

## 14. Checklist before a commit

- `scripts/check.sh` is green: format, lint, types, layers, tests, file size,
  translations.
- Files within the limit for their kind (§2), functions short and flat, names clear, no magic numbers.
- New inputs are validated and limited; no private data in logs.
- New strings exist in every language; new colours have a light and a dark value.
- Prompt, tool or model changed: the eval was run.
- The plan is updated if behaviour changed.

## 15. Principles

Correctness over speed · simplicity over complexity · clarity over cleverness ·
consistency over preference · measurement over opinion · honesty in the UI and in
reports.
