# Production-Grade Application Development Code Review & Suggestion Agent
## Comprehensive Blueprint, Architecture & Implementation Plan

### Executive Summary
This plan provides a complete blueprint for an AI-Powered Multi-Agent Code Review & Suggestion System, built with inspiration from platforms like CodeRabbit and Cursor Bugbot. The system automates pull request (PR) reviews, catches bugs and security vulnerabilities, enforces repo-level coding guidelines, and integrates with developer workflows (GitHub, GitLab, CI/CD).

The development strategy combines Codex/ OpenCode for rapid, automated codebase scaffolding with the Antigravity Framework philosophy (lightweight Python backends, serverless execution, minimal boilerplate).

To meet production standards, the system incorporates:
* **Hybrid Intelligence Strategy:** Blending deterministic static analysis (linters, secret scanners) with deep LLM reasoning.
* **Langfuse Monitoring:** Granular API tracing, latency tracking, token usage, and cost analytics.
* **Real-Time Visual Agent Dashboard:** A WebSocket/SSE-driven UI showing active agent states, node handoffs, and execution graphs.
* **Production-Grade Guardrails & Security:** HMAC webhook verification, JWT/OAuth2 authentication, agent tool execution boundaries, and prompt-injection defenses.

---

### 1. AI Model Selection & Reasoning Strategy
Models are selected from the available model catalog to balance speed, cost, and reasoning depth:

| Component / Agent | Selected Model | Primary Function | Justification |
| :--- | :--- | :--- | :--- |
| **Triage & Orchestrator Agent** | `azure/genailab-maas-gpt-4o-mini` | Diff classification, routing, and intent parsing | Sub-second latency, low token cost, high structured JSON parsing accuracy for routing tasks. |
| **Core Code Review Agent** | `genailab-maas-gpt-5.3-codex` | Syntactic bug detection, code refactoring, inline fix generation | State-of-the-art coding capabilities, accurate line-level code generation, and low hallucination rate on syntax structures. |
| **Security & Vulnerability Agent** | `azure_ai/genailab-maas-DeepSeek-R1` | Deep static analysis, OWASP vulnerability detection, logic exploit reasoning | Chain-of-Thought (CoT) reasoning ideal for identifying hidden race conditions, privilege escalations, and complex multi-file security vectors. |
| **PR Summarizer Agent** | `gemini-2.5-pro` | High-level PR changelogs, architecture summary, non-technical release notes | Large context window capacity to process multi-file diffs and produce cohesive Markdown summaries. |
| **Vector Search (RAG)** | `azure/genailab-maas-text-embedding-3-large` | Embedding repository history, coding guidelines, and past PR reviews | 3072-dimensional vector embeddings providing high retrieval accuracy for semantic code search. |

---

### 2. Multi-Agent System Architecture & Workflow

```
                        ┌─────────────────────────────────────────┐
                        │   GitHub / GitLab Webhook Event (PR)    │
                        └────────────────────┬────────────────────┘
                                             │ HMAC Verification
                                             ▼
                        ┌─────────────────────────────────────────┐
                        │   FastAPI Ingestion & Deterministic     │
                        │   Scrubbers (Secrets, PII, Regex)       │
                        └────────────────────┬────────────────────┘
                                             │
                                             ▼
                        ┌─────────────────────────────────────────┐
                        │      Triage & Orchestration Agent       │
                        │  (azure/genailab-maas-gpt-4o-mini)      │
                        └──────┬──────────────────┬───────────────┘
                               │                  │
           ┌───────────────────┘                  └──────────────────┐
           ▼                                                         ▼
┌──────────────────────────────┐                         ┌──────────────────────────────┐
│  Core Code Review Agent      │                         │ Security & Vulnerability     │
│  (genailab-maas-gpt-5.3-cdx) │                         │ Agent (DeepSeek-R1)          │
└──────────┬───────────────────┘                         └──────────┬───────────────────┘
           │                                                        │
           └───────────────────┐                  ┌─────────────────┘
                               ▼                  ▼
                        ┌─────────────────────────────────────────┐
                        │    Synthesizer & Verification Agent     │
                        │ (AST Verification & Line Bounds Check)  │
                        └────────────────────┬────────────────────┘
                                             │
                        ┌────────────────────┴────────────────────┐
                        ▼                                         ▼
         ┌──────────────────────────────┐         ┌──────────────────────────────┐
         │ Langfuse Tracing & Metrics   │         │ PR Output: GitHub Comments   │
         │ (Tokens, Costs, Latency)     │         │ & Real-Time Agent Dashboard  │
         └──────────────────────────────┘         └──────────────────────────────┘
```

#### Detailed Workflow Steps

1. **Trigger & Data Ingestion:**
   * Captures GitHub/GitLab PR webhooks (`pull_request.opened`, `pull_request.synchronize`).
   * Parses git diffs, file structures, AST maps, and repository configurations.

2. **Deterministic Brain Filtering (Saving AI Compute):**
   * Run local deterministic scanners (Semgrep, Gitleaks, Ruff, ESLint).
   * If changes are purely structural formatting or minor non-logic updates, complete early without invoking high-cost LLM agents.

3. **Context Retrieval (RAG):**
   * Query `text-embedding-3-large` via ChromaDB/Vector DB for relevant repository style guides, architecture rules, and past resolved PR bugs.

4. **Specialized Agent Execution:**
   * **Triage Agent:** Categorizes modified files (e.g., Auth/DB schema vs. CSS/UI).
   * **Core Code Review Agent:** Analyzes code logic, suggests optimization, generates inline patch blocks (```suggestion).
   * **Security Agent:** Evaluates OWASP Top 10 risks, injection vulnerabilities, and authorization checks.
   * **PR Summarizer:** Generates executive summaries and impact analysis.

5. **Synthesizer & Reflection Loop:**
   * Cross-checks suggested fixes against line numbers in the diff.
   * Validates that suggested Python/JS fixes parse properly without syntax errors.
   * Merges findings from all agents, removes duplicate warnings, and formats the output.

---

### 3. Production Security, Authentication & Guardrails
To ensure production-level safety, guardrails are enforced across system and agent layers:

#### System & Infrastructure Security
* **Webhook Authentication:** Validate every incoming git webhook request payload using HMAC-SHA256 signatures with a pre-shared secret.
* **API Authentication & RBAC:** The management dashboard uses OAuth2 + JWT (RS256) authentication. Access control is divided into roles: Admin, Lead Reviewer, and Developer.
* **Secret & PII Scrubbing:** Diffs pass through regex-based scrubbers (detecting AWS keys, JWT tokens, private SSH keys) before hitting LLM endpoints.
* **Network & Tool Execution Boundaries:** Agents run in isolated, read-only sandboxes. Agents cannot execute arbitrary bash scripts or modify live git repositories without explicit human confirmation.

#### Agent-Level Guardrails
* **Prompt Injection Defense:** Treat PR descriptions, commit messages, and external code comments as untrusted input. Encapsulate all incoming PR content in strict delimiters (e.g., `<untrusted_code_diff>...</untrusted_code_diff>`) with system instructions forbidding instruction-overrides.
* **Strict Output Schema Enforcement:** All LLM outputs use Pydantic / Instructor schemas to force structured JSON responses (containing `file_path`, `line_start`, `line_end`, `issue_type`, `suggested_fix`, and `confidence_score`).
* **Hallucination Verification:**
  * The Synthesizer verifies that the target line range actually exists in the PR diff.
  * Fix snippets are parsed with AST tools (`ast` module for Python, `babel` for JS) to guarantee syntactical correctness before posting.

---

### 4. Real-Time Visual Dashboard & Agent Status Tracker
A Next.js & Tailwind visual dashboard provides visibility into backend multi-agent operations for developers and lead engineers.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│  PR #142: Fix User Auth Token Expiry Race Condition                                   │
│  Status: AGENTS RUNNING   | Total Cost: $0.042 | Latency: 1.8s                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                        │
│  AGENT WORKFLOW TRACKER                                                                │
│  ┌────────────────┐     ┌────────────────┐     ┌────────────────┐     ┌─────────────┐  │
│  │ Webhook Ingest │ ──> │ Triage Agent   │ ──> │ Security Agent │ ──> │ Synthesizer │  │
│  │ [COMPLETED]    │     │ [COMPLETED]    │     │ [RUNNING...]   │     │ [PENDING]   │  │
│  └────────────────┘     └────────────────┘     └────────────────┘     └─────────────┘  │
│                                                                                        │
│  ACTIVE EXECUTION LOG (Server-Sent Events)                                            │
│  Triage Agent: Diff size 342 lines across 4 files. Classifying: [AUTH, DB].            │
│  Security Agent (DeepSeek-R1): Analyzing user_session.py for race condition            │
│  Security Agent: Detected potential unhandled JWT refresh token collision.             │
│                                                                                        │
│  LANGFUSE LIVE METRICS                                                                 │
│  Tokens Used: 4,120 (Prompt: 3,200 | Completion: 920) | Active Model: DeepSeek-R1     │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

#### Key Dashboard Capabilities
* **Live Directed Acyclic Graph (DAG) Execution View:**
  * Built using React Flow / Lucide, visualizing agent transitions in real time via WebSockets or Server-Sent Events (SSE).
  * Color codes nodes based on status: Idle (Gray), Running (Pulse Blue), Success (Green), Failed (Red), Human Review Needed (Yellow).
* **Interactive Human-in-the-Loop (HITL) Approval Checkpoint:**
  * When the Security Agent flags a critical vulnerability or high-risk DB migration, execution pauses and highlights the node on the dashboard.
  * Provides Approve, Reject, or Override controls for team leads before posting to GitHub.
* **Trace-Level Inspection:**
  * Allows users to click on any active or completed agent node to inspect raw prompt inputs, system context, retrieved RAG documents, and raw output JSON.

---

### 5. LLM Observability & Cost Tracking via Langfuse
Full observability into latency, token spend, model routing, and output quality is integrated using Langfuse.

```
                           ┌───────────────────────────┐
                           │   FastAPI / LangChain /   │
                           │   LangGraph Agent Core    │
                           └─────────────┬─────────────┘
                                         │
                                         │ Langfuse Python SDK
                                         │ (@observe() decorators)
                                         ▼
                           ┌───────────────────────────┐
                           │    Langfuse Trace Store   │
                           └─────────────┬─────────────┘
                                         │
           ┌─────────────────────────────┼─────────────────────────────┐
           ▼                             ▼                             ▼
┌────────────────────┐        ┌────────────────────┐        ┌────────────────────┐
│ Token & Cost Analytics│     │ Latency & Trace    │        │ Feedback & Score   │
│ - Cost per PR      │        │ Breakdown          │        │ - PR Comment       │
│ - Model Breakdown  │        │ - TTFT / Duration  │        │   Thumbs Up/Down   │
└────────────────────┘        └────────────────────┘        └────────────────────┘
```

#### Integration Plan
* **Trace Instrumentation:**
  * Wrap agent execution handlers using the `@observe()` decorator from the `langfuse` Python SDK.
  * Tag each trace with key metadata: `pr_id`, `repository`, `author`, `commit_sha`, and `agent_name`.
* **Cost Calculation & Tracking:**
  * Map cost calculations directly in Langfuse for each configured model (`gpt-4o-mini`, `gpt-5.3-codex`, `DeepSeek-R1`, `gemini-2.5-pro`).
  * Track usage parameters: Prompt Tokens, Completion Tokens, Total Cost ($), and Time-To-First-Token (TTFT).
* **Evaluation & Feedback Loop:**
  * Track feedback when developers react to bot comments on GitHub/GitLab (e.g., 👍 = +1 score, 👎 = -1 score, applying a suggested commit = +2 score).
  * Aggregate these scores in Langfuse to track prompt performance and detect regressions over time.

---

### 6. Data Architecture & RAG Pipeline

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│  DATA PROCESSING PIPELINE                                                              │
├────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                        │
│  1. Source Ingestion  ──> 2. PII / Secret Stripping ──> 3. AST Semantic Chunking        │
│     - Raw Git Diffs          - Gitleaks Regex              - Parse classes/functions   │
│     - Repo PR History        - Mask Credentials            - Exclude import boilerplate│
│                                                                                        │
│  4. Vector Store      ──> 5. Context Retrieval      ──> 6. Agent Context Injection     │
│     - ChromaDB / Milvus      - Hybrid BM25 + Cosine        - Insert relevant rules   │
│     - text-embedding-3       - Top-k = 5 chunks            into prompt template      │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

* **Relational Storage (PostgreSQL / SQLite):** Stores PR metadata, run status, agent logs, user roles, and system configuration settings.
* **Vector Storage (ChromaDB):** Stores embeddings of repository architecture guidelines, coding conventions, and historical bug fixes.
* **Preprocessing & Chunking:** Uses language-aware Abstract Syntax Tree (AST) parsers to chunk source code along natural function/class boundaries rather than rigid character counts.

---

### 7. Step-by-Step Technical Build Plan ( Codex / OpenCode & Antigravity)

#### Phase 1: Environment Setup & Core Backend Scaffolding
Use Claude Code / OpenCode to generate the FastAPI project structure adhering to the Antigravity pattern:

```
/app
  ├── main.py                  # FastAPI Application Entry
  ├── /agents                  # Multi-Agent logic definitions
  │     ├── triage.py
  │     ├── code_reviewer.py
  │     ├── security.py
  │     └── synthesizer.py
  ├── /core
  │     ├── config.py          # Environment Variables & LLM Keys
  │     ├── security.py        # HMAC Verification & JWT Auth
  │     ├── guardrails.py      # Secret Scrubbing & AST Validation
  │     └── observability.py   # Langfuse Tracing Decorators
  ├── /services
  │     ├── github.py          # GitHub App API Client
  │     └── vector_store.py    # ChromaDB & Embedding Wrappers
  └── /ui                      # Next.js Dashboard Frontend
```

#### Phase 2: Agent Orchestration & Guardrails
* Implement agent pipelines using LangGraph / AutoGen.
* Implement system guardrails:
  * Input sanitizer for untrusted git content.
  * Pydantic models for structured agent outputs.
  * AST line-verification check within `synthesizer.py`.

#### Phase 3: Langfuse & Real-Time SSE Dashboard
* Configure `@observe()` decorators across all agent execution methods.
* Build Server-Sent Events (SSE) endpoints in FastAPI (`/api/v1/stream/pr/{pr_id}`) to push real-time agent updates.
* Connect the Next.js UI using React Flow to visualize active execution pipelines and render live token/cost analytics.

#### Phase 4: GitHub Action & CI/CD Integration
* Register a GitHub App with permissions for `Pull Requests: Read & Write` and `Contents: Read`.
* Set up a GitHub Action workflow to trigger review workflows automatically upon code submission.

---

### 8. Testing, QA, and Evaluation Framework

| Test Layer | Evaluation Focus | Tooling / Strategy | Target Metric |
| :--- | :--- | :--- | :--- |
| **Unit & Integration** | Webhook verification, Secret scrubbing, AST parsing | `pytest`, `pytest-asyncio` | 100% test pass rate |
| **Agent Guardrails** | Prompt injection resilience, Schema validation | Synthetic test suite of malicious PR inputs | 0 unauthorized tool executions |
| **Accuracy & Precision** | Defect identification, False positive rate | Benchmark dataset of 50 PRs (with intentional OWASP bugs & clean code) | > 85% Precision, < 10% False Positives |
| **Performance & Cost** | Review duration, Token efficiency | Langfuse analytics dashboard | < 15s total processing time, < $0.10 cost/PR |

---
<!-- 
### 9. Demo Readiness & Jury Presentation Strategy

#### Demonstration Script
```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│  LIVE JURY DEMONSTRATION FLOW                                                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                        │
│  STEP 1: Dashboard View                                                                │
│  Show the Next.js Dashboard displaying zero active runs and real-time cost metrics.   │
│                                                                                        │
│  STEP 2: Open Pull Request on GitHub                                                   │
│  Submit a PR containing an SQL Injection risk and an unhandled async error.            │
│                                                                                        │
│  STEP 3: Live Agent Visualization                                                      │
│  Switch to the Dashboard. Watch the DAG graph illuminate:                              │
│  - Triage Agent isolates `db/user_repo.py`.                                            │
│  - Security Agent (DeepSeek-R1) flags the unescaped query string.                     │
│  - Langfuse panel updates token count and cost in real time ($0.03).                   │
│                                                                                        │
│  STEP 4: Guardrail Checkpoint (HITL)                                                   │
│  Show the Security Agent flagging the change as "HIGH RISK". Demonstrate the UI        │
│  pause for human sign-off before approving execution.                                  │
│                                                                                        │
│  STEP 5: GitHub Inline Comment Output                                                  │
│  Return to GitHub. Show the formatted inline comment with an actionable `Apply Fix`    │
│  button. Click "Commit Suggestion" and show CI passing cleanly.                        │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

#### Key Value Pitch to the Jury
* **Engineered Cost-Effectiveness:** By running local static analyzers first and using specialized models (`gpt-4o-mini` for triage, `DeepSeek-R1` for security reasoning), the system cuts LLM token costs significantly compared to single-prompt approaches.
* **Complete Observability:** Full trace visibility via Langfuse provides complete transparency into token usage, processing time, and API spend per review.
* **Developer-Centric UX:** Combines background native Git integration with an interactive status tracking dashboard to balance automated efficiency with user control. -->
