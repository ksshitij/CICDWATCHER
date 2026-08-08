import type {
  Finding,
  PendingReview,
  ReviewRun,
  ReviewRunDetail,
  SystemHealth,
  TokenResponse,
  User,
} from "./types";

// Backend origin. Override with NEXT_PUBLIC_API_BASE for non-local deployments.
export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8080";

const ACCESS_KEY = "mc.access";
const REFRESH_KEY = "mc.refresh";

export function streamUrl(prId: string): string {
  return `${API_BASE}/api/v1/stream/pr/${encodeURIComponent(prId)}`;
}

// ── Token storage ──────────────────────────────────────────────────────

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(REFRESH_KEY);
}

export function storeTokens(access: string, refresh: string): void {
  window.localStorage.setItem(ACCESS_KEY, access);
  window.localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens(): void {
  window.localStorage.removeItem(ACCESS_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
}

// ── Single-flight refresh (avoids stampedes on 401s) ───────────────────

let refreshPromise: Promise<string | null> | null = null;

async function doRefresh(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;
  try {
    const res = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) {
      clearTokens();
      return null;
    }
    const data: TokenResponse = await res.json();
    storeTokens(data.access_token, data.refresh_token);
    return data.access_token;
  } catch {
    clearTokens();
    return null;
  }
}

/** Exchange the refresh token once even when many requests 401 together.
 *  The backend rotates (revokes) refresh tokens on each use, so concurrent
 *  refreshes must be coalesced or one of them fails and logs the user out. */
async function refreshAccessToken(): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = doRefresh().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}

/** Wrap fetch: attach Bearer token and transparently refresh on expiry. */
export async function authFetch(
  path: string,
  init: RequestInit = {},
  { retried = false }: { retried?: boolean } = {},
): Promise<Response> {
  const token = getAccessToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });

  if (res.status === 401 && !retried) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      return authFetch(path, init, { retried: true });
    }
  }
  return res;
}

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : detail;
    } catch {
      /* keep default detail */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

// ── Auth ───────────────────────────────────────────────────────────────

export async function apiLogin(
  identity: string,
  password: string,
): Promise<TokenResponse> {
  const res = await fetch(`${API_BASE}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ identity, password }),
  });
  const data = await json<TokenResponse>(res);
  storeTokens(data.access_token, data.refresh_token);
  return data;
}

export async function apiSignup(
  email: string,
  username: string,
  password: string,
): Promise<TokenResponse> {
  const res = await fetch(`${API_BASE}/api/v1/auth/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, username, password }),
  });
  const data = await json<TokenResponse>(res);
  storeTokens(data.access_token, data.refresh_token);
  return data;
}

export async function apiLogout(): Promise<void> {
  const refresh = getRefreshToken();
  if (refresh) {
    await fetch(`${API_BASE}/api/v1/auth/logout`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    }).catch(() => undefined);
  }
  clearTokens();
}

export async function apiMe(): Promise<User> {
  return json<User>(await authFetch("/api/v1/auth/me"));
}

export async function apiChangePassword(
  currentPassword: string,
  newPassword: string,
): Promise<void> {
  const res = await authFetch("/api/v1/auth/change-password", {
    method: "POST",
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new Error(
      data?.detail ?? (res.status === 401 ? "Current password is incorrect" : `Failed (${res.status})`),
    );
  }
}

// ── Reviews ────────────────────────────────────────────────────────────

export async function simulateReview(): Promise<{ pr_id: string }> {
  return json<{ pr_id: string }>(
    await authFetch("/api/v1/review/simulate", {
      method: "POST",
      body: JSON.stringify({}),
    }),
  );
}

export async function triggerReview(
  repoName: string,
  prNumber: number,
  dryRun = false,
): Promise<{ status: string; repo: string; pr: string }> {
  return json(
    await authFetch("/api/v1/review/trigger", {
      method: "POST",
      body: JSON.stringify({ repo_name: repoName, pr_number: prNumber, dry_run: dryRun }),
    }),
  );
}

export async function getPending(prId: string): Promise<PendingReview> {
  return json(await authFetch(`/api/v1/review/${encodeURIComponent(prId)}/pending`));
}

export type DecisionKind = "approve" | "reject" | "override";

export async function submitDecision(
  prId: string,
  decision: DecisionKind,
  opts: { note?: string; findings?: Finding[] } = {},
): Promise<void> {
  const res = await authFetch(`/api/v1/review/${encodeURIComponent(prId)}/decision`, {
    method: "POST",
    body: JSON.stringify({ decision, note: opts.note ?? "", findings: opts.findings }),
  });
  if (!res.ok) throw new Error(`decision failed: ${res.status}`);
}

// ── History ────────────────────────────────────────────────────────────

export async function apiHistory(
  page = 1,
  pageSize = 20,
  repo?: string,
): Promise<{ total: number; page: number; page_size: number; runs: ReviewRun[] }> {
  const params = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (repo) params.set("repo", repo);
  return json(await authFetch(`/api/v1/history?${params.toString()}`));
}

export async function apiRunDetail(runId: number): Promise<ReviewRunDetail> {
  return json(await authFetch(`/api/v1/history/${runId}`));
}

// ── Admin / system ─────────────────────────────────────────────────────

export async function apiSystemHealth(): Promise<SystemHealth> {
  return json(await fetch(`${API_BASE}/api/v1/system/health`));
}

export async function apiSystemConfig(): Promise<{ config: Record<string, unknown> }> {
  return json(await authFetch("/api/v1/system/config"));
}

export async function apiSystemDoctor(): Promise<{
  healthy: boolean;
  mock_mode: boolean;
  checks: { component: string; ok: boolean; mode?: string }[];
  issues: { field: string; hint: string }[];
}> {
  return json(await authFetch("/api/v1/system/doctor", { method: "POST" }));
}

export async function apiAdminUsers(): Promise<{ users: User[] }> {
  return json(await authFetch("/api/v1/admin/users"));
}

export async function apiAdminCreateUser(
  email: string,
  username: string,
  password: string,
  role: string,
): Promise<User> {
  return json(
    await authFetch("/api/v1/admin/users", {
      method: "POST",
      body: JSON.stringify({ email, username, password, role }),
    }),
  );
}

export async function apiAdminPatchUser(
  userId: number,
  patch: { role?: string; is_active?: boolean },
): Promise<User> {
  return json(
    await authFetch(`/api/v1/admin/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  );
}

export async function apiAdminStats(): Promise<{
  users: number;
  runs: number;
  findings: number;
  tokens: number;
  cost_usd: number;
  recent_runs: {
    id: number;
    pr_id: string;
    repo_name: string;
    status: string;
    findings_count: number;
    total_cost_usd: number;
    started_at: string | null;
  }[];
}> {
  return json(await authFetch("/api/v1/admin/stats"));
}

// ── Local repository watcher ───────────────────────────────────────────

export interface LocalRepoStatus {
  configured: boolean;
  repo_path?: string | null;
  repo_name?: string | null;
  available?: boolean;
  reason?: string;
  branch?: string | null;
  head_sha?: string | null;
  last_processed_sha?: string | null;
  processed_count?: number;
  pending_count?: number;
  recent?: {
    sha: string;
    title: string;
    author?: string | null;
    pr_id: string;
    diff_chars: number;
    dispatched_at: string;
  }[];
}

export async function apiLocalStatus(): Promise<LocalRepoStatus> {
  return json(await authFetch("/api/v1/local/status"));
}

export async function apiLocalScan(): Promise<{ status: string; dispatched: number; shas: string[] }> {
  return json(await authFetch("/api/v1/local/scan", { method: "POST" }));
}
