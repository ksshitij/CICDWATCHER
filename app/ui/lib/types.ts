// Mirrors app/core/events.py:AgentEvent and the finding schema.

export type Stage =
  | "webhook_ingest"
  | "triage"
  | "code_reviewer"
  | "security"
  | "summarizer"
  | "synthesizer"
  | "approval"
  | "pipeline";

export type Status =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "skipped"
  | "human_review"
  | "done";

export interface AgentEvent {
  pr_id: string;
  stage: Stage;
  status: Status;
  message: string;
  timestamp: number;
  model: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  cost_usd: number;
  cumulative_tokens: number;
  cumulative_cost_usd: number;
  terminal: boolean;
}

export interface Finding {
  file_path: string;
  line_start: number;
  line_end: number;
  issue_type: string;
  severity: "info" | "low" | "medium" | "high" | "critical";
  title: string;
  description: string;
  suggested_fix: string | null;
  confidence_score: number;
  agent_name: string;
}

export interface PendingReview {
  pr_id: string;
  repo_name: string;
  created_at: number;
  flagged_count: number;
  findings: Finding[];
}

export const STAGE_LABELS: Record<Exclude<Stage, "pipeline">, string> = {
  webhook_ingest: "Webhook Ingest",
  triage: "Triage Agent",
  code_reviewer: "Code Review",
  security: "Security Agent",
  summarizer: "PR Summarizer",
  synthesizer: "Synthesizer",
  approval: "Approval Gate",
};

export const STAGE_ORDER: Exclude<Stage, "pipeline">[] = [
  "webhook_ingest",
  "triage",
  "code_reviewer",
  "security",
  "summarizer",
  "synthesizer",
  "approval",
];

// ── Auth & persistence (mirrors app/models.py + app/api/*) ─────────────

export interface User {
  id: number;
  email: string;
  username: string;
  role: "admin" | "lead_reviewer" | "developer";
  is_active: boolean;
  created_at: string | null;
  last_login_at: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface ReviewRun {
  id: number;
  pr_id: string;
  repo_name: string;
  commit_sha: string;
  author: string | null;
  title: string;
  status: "running" | "completed" | "failed" | "held";
  approval_status: string;
  findings_count: number;
  dropped_findings: number;
  total_tokens: number;
  total_cost_usd: number;
  budget_exceeded: boolean;
  languages: string[];
  started_at: string | null;
  finished_at: string | null;
}

export interface ReviewRunDetail extends ReviewRun {
  summary: string;
  findings: Finding[];
}

export interface SystemHealth {
  status: string;
  components: {
    database: string;
    llm_gateway: string;
    vector_store: string;
    auth: { enabled: boolean; scheme: string };
  };
  environment: string;
  timestamp: string;
}
