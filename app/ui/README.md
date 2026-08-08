# Agent Dashboard (Next.js + React Flow)

Real-time visual dashboard for the AI multi-agent code review backend
(plan.md §4): a live DAG of agent handoffs, streaming execution log, Langfuse
token/cost metrics, and the Human-in-the-Loop approval checkpoint.

## Stack

- **Next.js 15** (App Router) + **React 19**
- **@xyflow/react** (React Flow 12) for the live DAG
- **Tailwind CSS** + **lucide-react** icons
- Native **EventSource** consuming the backend SSE stream

## Run

The backend (FastAPI) must be running first — see the repo root README:

```bash
uvicorn app.main:app --port 8080
```

Then the dashboard:

```bash
cd app/ui
cp .env.local.example .env.local   # points at http://localhost:8080
npm install
npm run dev                        # http://localhost:3000
```

Click **Run Simulation** to trigger a review and watch the DAG illuminate. The
sample diff contains a critical finding, so the pipeline pauses at the
**Approval Gate** — approve, override (post a selected subset), or reject.

## Structure

```
app/
  layout.tsx          root layout + global styles
  page.tsx            dashboard composition
components/
  AgentDag.tsx        React Flow DAG with status-colored nodes
  ApprovalPanel.tsx   HITL approve / override / reject controls
  EventLog.tsx        streaming SSE execution log
  MetricsPanel.tsx    live token / cost / model metrics
  Controls.tsx        connect + simulate controls
lib/
  types.ts            AgentEvent / Finding types (mirror the backend)
  api.ts              REST calls (simulate, pending, decision)
  useReviewStream.ts  SSE subscription + state reducer
```

## Configuration

`NEXT_PUBLIC_API_BASE` (in `.env.local`) sets the backend origin. The backend
allows this origin via `CORS_ORIGINS` (default `http://localhost:3000`).
