# AI-Powered Multi-Agent Code Review & Suggestion System

Production-grade, multi-agent PR review backend (FastAPI) that catches bugs and
security vulnerabilities, enforces coding guidelines, and posts inline
suggestions to GitHub pull requests. Built to the blueprint in [`plan.md`](plan.md).

This repository currently implements **Phase 1** (environment & core backend
scaffolding) and the **foundational structures for Phase 2** (agent
orchestration & guardrails), plus the dashboard/auth/history layer.

## Capabilities

- **Multi-agent pipeline** — triage → code review (`gpt-5.3-codex`) + security
  (`DeepSeek-R1`) + PR summarizer (`gemini-2.5-pro`) → synthesizer with AST &
  line-range verification → HITL approval gate → GitHub inline comments.
- **Secret/PII guardrail** — every LLM-facing diff is scrubbed before it reaches
  an agent (`app/core/guardrails.py`).
- **Multi-language awareness** — language detection across ~50 extensions and
  tree-sitter syntax verification for agent fixes with a heuristic fallback
  (`app/core/languages.py`). Detected languages are injected into agent prompts
  and stored per review run.
- **Offline (mock) mode** — set `MOCK_LLM=true` and the whole pipeline, SSE
  dashboard, and persistence run with **no API key** using a deterministic
  rule-based stand-in (`app/core/mock_llm.py`). Flip to `false` once
  `LLM_API_KEY` is configured.
- **Full auth** — signup/login (email or username), bcrypt password hashing,
  RS256 JWT (with HS256 `JWT_SECRET` fallback), opaque rotating refresh tokens
  stored hashed, RBAC (`admin` / `lead_reviewer` / `developer`). First account
  on a fresh deploy is bootstrapped as admin.
- **Persistent review history** — every run (status, findings snapshot,
  languages, token/cost totals, budget flag) is stored in SQLite/Postgres and
  exposed via `GET /api/v1/history`.
- **Ops hardening** — per-IP rate limiting (stricter on auth), security
  headers, request-id structured logging (text or JSON), `GET /api/v1/system/health`,
  a masked config view, and a `POST /api/v1/system/doctor` misconfig checker.
- **Docker** — `Dockerfile` + `docker-compose.yml` (persistent volume for the
  database).

## Architecture

```
GitHub Webhook ──HMAC──> FastAPI ingest ──scrub──> Triage agent
                                                      │
                                    ┌─────────────────┴─────────────────┐
                                    ▼                                   ▼
                             Code Review agent                  Security agent
                             (gpt-5.3-codex)                    (DeepSeek-R1)
                                    └─────────────────┬─────────────────┘
                                                      ▼
                                        Synthesizer (AST + line-range verify)
                                                      ▼
                                        GitHub inline comments + Langfuse traces
```

## Project layout

| Path | Responsibility |
| --- | --- |
| `app/main.py` | FastAPI app: health + `POST /api/v1/webhook/github` |
| `app/core/config.py` | Pydantic `BaseSettings` for all secrets/models |
| `app/core/security.py` | HMAC-SHA256 webhook verification + JWT (RS256) auth/RBAC |
| `app/core/guardrails.py` | Secret/PII scrubbing, AST syntax + line-range verification |
| `app/core/observability.py` | Langfuse client + `observe_agent` decorator |
| `app/core/llm.py` | Shared OpenAI-compatible gateway client + structured output |
| `app/agents/schemas.py` | Pydantic structured-output contracts |
| `app/agents/{triage,code_reviewer,security,summarizer,synthesizer}.py` | The agents |
| `app/services/rag.py` | RAG retrieval + guideline seeding |
| `app/agents/orchestrator.py` | Async pipeline wiring the agents together |
| `app/services/github.py` | GitHub API: fetch diffs, post inline reviews |
| `app/services/vector_store.py` | ChromaDB RAG with `text-embedding-3-large` |
| `app/core/events.py` | Real-time SSE event bus + per-PR emitter (Phase 3) |
| `app/core/pricing.py` | Approximate per-model token cost estimation |
| `app/core/languages.py` | Multi-language detection + tree-sitter/heuristic syntax verification |
| `app/core/mock_llm.py` | Deterministic offline LLM stand-in (`MOCK_LLM=true`) |
| `app/core/ratelimit.py` | Sliding-window per-IP rate limiting middleware |
| `app/core/logging.py` | Request-id-aware structured logging (text/JSON) |
| `app/core/middleware.py` | Request-id, access-log, and security-header middleware |
| `app/core/db.py` | Async SQLModel engine + `init_db` (best-effort, keeps server alive) |
| `app/models.py` | SQLModel tables: `User`, `RefreshToken`, `ReviewRun` |
| `app/api/auth.py` | Signup / login / refresh / logout / profile endpoints |
| `app/api/history.py` | Paginated review-run history API |
| `app/api/admin.py` | Admin: user mgmt, stats, system health/config/doctor |
| `app/services/runs.py` | Best-effort persistence of review runs |
| `app/api/stream.py` | `GET /api/v1/stream/pr/{pr_id}` SSE endpoint |
| `app/api/review.py` | Manual / simulated review triggers for the demo |
| `app/static/dashboard.html` | Runnable real-time agent dashboard |
| `app/ui/` | Next.js dashboard scaffold (production UI) |

## Model routing (`plan.md` §1)

| Agent | Model |
| --- | --- |
| Triage / orchestration | `azure/genailab-maas-gpt-4o-mini` |
| Core code review | `genailab-maas-gpt-5.3-codex` |
| Security & vulnerability | `azure_ai/genailab-maas-DeepSeek-R1` |
| PR summarizer | `gemini-2.5-pro` |
| Embeddings (RAG) | `azure/genailab-maas-text-embedding-3-large` |

All models are served by an OpenAI-compatible gateway at `https://genailab.tcs.in/v1`
(note the `/v1` suffix — the SDK appends `/chat/completions`).

### Gateway compatibility notes

The gateway fronts heterogeneous models via LiteLLM, so `app/core/llm.py`
adapts the request per model (verified live):

- **TLS:** behind corporate SSL inspection, the default `certifi` bundle does
  not trust the gateway cert. `app/core/tls.py` uses the OS trust store via
  `truststore` (what `curl` does). Pin a PEM with `SSL_CA_BUNDLE` if preferred.
- **Temperature:** GPT-5 family models (incl. `gpt-5.3-codex`) reject
  `temperature≠1`, so it is omitted for them.
- **JSON mode:** `gpt-5.3-codex` routes through Azure's Responses API where
  `response_format=json_object` 400s, so it is omitted for codex and the
  response is parsed from the prompt-instructed JSON via a salvage parser.

## Setup

```bash
cd app
python -m venv .venv && source .venv/Scripts/activate   # Windows Git Bash
pip install -r requirements.txt
cp .env.example .env   # then fill in secrets
```

## Run

Run fully offline first (no API key — deterministic mock agents):

```bash
# app/.env  →  MOCK_LLM=true  (everything else stays at defaults)
uvicorn app.main:app --reload --port 8080
```

Or via Docker (production image with a persistent DB volume):

```bash
docker compose up -d --build
```

Health check:

```bash
curl http://localhost:8080/api/v1/health
```

Dashboard & API are on `http://localhost:8080`; OpenAPI docs at
`http://localhost:8080/docs`. With `AUTH_ENABLED=true`, sign up on the dashboard
(first account becomes admin) or:

```bash
curl -X POST http://localhost:8080/api/v1/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","username":"you","password":"SuperSecret123!"}'
```

## Real-time dashboard (Phase 3)

Open the live agent dashboard and click **Run Simulation** to watch the DAG
illuminate as agents execute, with live token/cost metrics streamed over SSE:

```
http://localhost:8080/dashboard
```

Trigger a run without GitHub (returns the SSE stream URL):

```bash
curl -X POST http://localhost:8080/api/v1/review/simulate \
  -H "Content-Type: application/json" -d '{"pr_id":"demo-1"}'
```

Then subscribe to the event stream directly:

```bash
curl -N http://localhost:8080/api/v1/stream/pr/demo-1
```

Events carry per-stage status (`pending → running → completed/failed/skipped`),
per-event and cumulative token counts, and estimated USD cost. The stream
replays buffered history to late subscribers and closes on the terminal
`pipeline:done` event.

## GitHub integration & CI/CD (Phase 4)

Two ways to trigger reviews on real PRs — see [docs/github-app-setup.md](docs/github-app-setup.md):

- **Webhook service** — a registered GitHub App (`Pull requests: R/W`,
  `Contents: R`) posts to `POST /api/v1/webhook/github`. Installation tokens are
  minted/refreshed by [github_auth.py](app/services/github_auth.py) (App JWT →
  installation access token).
- **GitHub Actions** — [`.github/workflows/ai-code-review.yml`](.github/workflows/ai-code-review.yml)
  runs the CLI on every non-draft PR using the job's `GITHUB_TOKEN`.

Run a review from the command line (also how CI invokes it):

```bash
python -m app.cli --repo owner/name --pr 42            # post inline comments
python -m app.cli --repo owner/name --pr 42 --dry-run  # print only
```

## Local repository watcher (CICD WATCHER)

Watch a git repository on disk and review every new commit automatically, live
on the dashboard and recorded in History — no GitHub App or webhook needed:

```bash
# app/.env
LOCAL_REPO_PATH=C:\path\to\my\repo   # absolute path to a git checkout
LOCAL_REPO_POLL_SECONDS=15           # how often new commits are detected
LOCAL_REPO_INITIAL_COMMITS=5         # backfill this many on first start
```

When configured, the backend polls the repo, runs the full multi-agent pipeline
on each new commit (detecting the diff via `git`), and streams the DAG events
over SSE to the dashboard. The **Local repository watcher** panel shows repo
state, recent reviewed commits, and a **Scan now** button. Runs appear under
**History** like any other review.

```bash
# API
GET  http://localhost:8080/api/v1/local/status   # watcher state
POST http://localhost:8080/api/v1/local/scan     # scan for new commits now
```

Local scans auto-approve (nothing is posted to GitHub, so no HITL gate blocks
them); set `LOCAL_REPO_AUTO_APPROVE=false` to require manual approval of local
commits too.

## RAG knowledge base (plan.md §6)

Agents retrieve relevant repository guidelines from ChromaDB (embedded with
`text-embedding-3-large`) and inject them into their prompts. A starter
guideline set is auto-seeded on first use; manage the store via:

```bash
# seed the default coding guidelines
curl -X POST http://localhost:8080/api/v1/knowledge/seed
# ingest your own conventions
curl -X POST http://localhost:8080/api/v1/knowledge \
  -H "Content-Type: application/json" \
  -d '{"documents":[{"id":"style-1","text":"Use snake_case for functions."}]}'
```

Disable with `RAG_ENABLED=false`. Retrieval degrades gracefully — a store or
embedding failure never blocks a review.

## Tests

Deterministic, offline suite (guardrails, multi-language detection & syntax
verification, HMAC, HITL gate, event bus, RAG, mock LLM, auth API,
orchestrator end-to-end, and run persistence) — no API keys or network needed:

```bash
pytest
```

## Human-in-the-Loop approval checkpoint (plan.md §4)

When synthesis surfaces a high-risk finding (any `critical`, or `security ≥ high`),
the pipeline **pauses** before posting to GitHub and emits an `approval` /
`human_review` event (yellow node). A Lead Reviewer then decides:

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/review/pending` | List all paused reviews |
| `GET /api/v1/review/{pr_id}/pending` | Findings awaiting sign-off for a PR |
| `POST /api/v1/review/{pr_id}/decision` | `approve` · `reject` · `override` |

The paused pipeline (a background task) is bridged to the decision request via an
`asyncio.Future` in `app/core/hitl.py`. Outcomes:

- **approve** → findings posted as-is.
- **override** → post only the lead-edited subset (`findings` in the body).
- **reject** → nothing posted.
- **timeout** (`HITL_TIMEOUT_SECONDS`) → held, nothing posted.

The dashboard renders the checkpoint with per-finding checkboxes and
Approve / Override / Reject controls. Decision endpoints require an Admin or Lead
Reviewer JWT when `AUTH_ENABLED=true`; in dev they are open.

Example — approve a paused review:

```bash
curl -X POST http://localhost:8080/api/v1/review/demo-1/decision \
  -H "Content-Type: application/json" -d '{"decision":"approve","note":"verified"}'
```

## Security model (`plan.md` §3)

- **Webhook integrity:** every payload is HMAC-SHA256 verified in constant time
  before processing; the server fails closed if no secret is configured.
- **Secret scrubbing:** diffs pass through Gitleaks-style regex redaction
  (AWS keys, private keys, JWTs, tokens, PII) before reaching any LLM.
- **Prompt-injection containment:** untrusted PR content is wrapped in strict
  delimiters and agents are instructed to treat it as data only.
- **Hallucination guardrails:** the synthesizer verifies each finding's line
  range exists in the diff and that every suggested fix parses via `ast`.

## Status

- [x] Phase 1 — environment & core backend scaffolding
- [x] Phase 2 (foundational) — agents, orchestrator, structured outputs, guardrails
- [x] Phase 3 — Langfuse `@observe` instrumentation + SSE event stream + live dashboard
- [x] Phase 3 — Human-in-the-Loop approval checkpoint (pause / approve / reject / override)
- [x] Phase 4 — GitHub App auth + Actions workflow + CLI runner + test suite
- [x] Frontend — Next.js + React Flow dashboard (live DAG, SSE, metrics, HITL)
```
