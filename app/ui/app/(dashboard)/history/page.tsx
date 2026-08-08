"use client";

import { useCallback, useEffect, useState } from "react";
import { ChevronDown, ChevronRight, History } from "lucide-react";
import { apiHistory, apiRunDetail } from "@/lib/api";
import type { ReviewRun, ReviewRunDetail } from "@/lib/types";

const STATUS_STYLE: Record<string, string> = {
  running: "text-[#eab308] border-[#eab308]/30 bg-[#eab308]/10",
  completed: "text-[#22c55e] border-[#22c55e]/30 bg-[#22c55e]/10",
  failed: "text-[#ef4444] border-[#ef4444]/30 bg-[#ef4444]/10",
  held: "text-[#eab308] border-[#eab308]/30 bg-[#eab308]/10",
};

const SEVERITY_STYLE: Record<string, string> = {
  critical: "text-[#ef4444]",
  high: "text-[#ef4444]",
  medium: "text-[#eab308]",
  low: "text-[#4f8cff]",
  info: "text-muted",
};

function fmtTime(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "—" : d.toLocaleString();
}

function RunRow({ run }: { run: ReviewRun }) {
  const [open, setOpen] = useState(false);
  const [detail, setDetail] = useState<ReviewRunDetail | null>(null);
  const [loading, setLoading] = useState(false);

  async function toggle() {
    const next = !open;
    setOpen(next);
    if (next && !detail) {
      setLoading(true);
      try {
        setDetail(await apiRunDetail(run.id));
      } catch {
        /* ignore */
      } finally {
        setLoading(false);
      }
    }
  }

  return (
    <>
      <tr className="border-b border-border/60 hover:bg-panel/50 cursor-pointer" onClick={toggle}>
        <td className="px-4 py-3">
          <span className="inline-flex items-center gap-1 text-muted">
            {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
            <span className="text-[#e6edf6]">#{run.id}</span>
          </span>
        </td>
        <td className="px-4 py-3 font-mono text-[13px]">{run.repo_name}</td>
        <td className="px-4 py-3 text-[13px]">PR #{run.pr_id}</td>
        <td className="px-4 py-3">
          <span className={`text-[11px] font-mono px-2 py-1 rounded-full border ${STATUS_STYLE[run.status] ?? ""}`}>
            {run.status}
          </span>
        </td>
        <td className="px-4 py-3">
          <span className="flex gap-1 flex-wrap">
            {(run.languages ?? []).slice(0, 3).map((l) => (
              <span key={l} className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-panel-2 border border-border text-muted">
                {l}
              </span>
            ))}
          </span>
        </td>
        <td className="px-4 py-3 text-[13px]">{run.findings_count}</td>
        <td className="px-4 py-3 text-[13px]">${run.total_cost_usd.toFixed(4)}</td>
        <td className="px-4 py-3 text-[13px] text-muted">{fmtTime(run.started_at)}</td>
      </tr>
      {open && (
        <tr>
          <td colSpan={8} className="px-4 pb-4">
            <div className="rounded-lg border border-border bg-panel-2 p-4 grid gap-3">
              {loading && <p className="text-[13px] text-muted">Loading findings…</p>}
              {detail?.summary && <p className="text-[13px] text-muted">{detail.summary}</p>}
              {!loading && (!detail || detail.findings.length === 0) && (
                <p className="text-[13px] text-muted">No findings recorded for this run.</p>
              )}
              <div className="grid gap-2">
                {(detail?.findings ?? []).map((f, i) => (
                  <div key={i} className="rounded-md border border-border bg-[#0b0f17] p-3">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className={`text-[12px] font-bold ${SEVERITY_STYLE[f.severity]}`}>
                        {f.severity.toUpperCase()}
                      </span>
                      <span className="text-[13px] font-medium">{f.title}</span>
                      <span className="text-[11px] font-mono text-muted ml-auto">
                        {f.file_path}:{f.line_start}
                      </span>
                    </div>
                    <p className="text-[13px] text-muted mt-1">{f.description}</p>
                    {f.suggested_fix && (
                      <pre className="mt-2 text-[12px] font-mono bg-panel border border-border rounded-md p-2 overflow-x-auto">
                        {f.suggested_fix}
                      </pre>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export default function HistoryPage() {
  const [runs, setRuns] = useState<ReviewRun[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [repo, setRepo] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const pageSize = 20;

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiHistory(page, pageSize, repo || undefined);
      setRuns(data.runs);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load history.");
    } finally {
      setLoading(false);
    }
  }, [page, repo]);

  useEffect(() => {
    void load();
  }, [load]);

  const pages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="max-w-[1100px] mx-auto px-6 py-6 grid gap-5">
      <header className="flex items-center gap-3 flex-wrap">
        <h1 className="flex items-center gap-2 text-[17px] font-semibold">
          <History size={18} /> Review History
        </h1>
        <div className="flex-1" />
        <input
          className="bg-panel border border-border rounded-lg px-3 py-1.5 text-sm outline-none focus:border-[#4f8cff] w-56"
          placeholder="Filter by repo (owner/name)"
          value={repo}
          onChange={(e) => {
            setRepo(e.target.value);
            setPage(1);
          }}
        />
      </header>

      {error && (
        <p className="text-[13px] text-[#ef4444] bg-[#ef4444]/10 border border-[#ef4444]/30 rounded-lg px-3 py-2">
          {error}
        </p>
      )}

      <div className="rounded-xl border border-border overflow-hidden">
        <table className="w-full text-left">
          <thead className="bg-panel text-[11px] uppercase tracking-widest text-muted">
            <tr>
              <th className="px-4 py-3 font-bold">Run</th>
              <th className="px-4 py-3 font-bold">Repository</th>
              <th className="px-4 py-3 font-bold">PR</th>
              <th className="px-4 py-3 font-bold">Status</th>
              <th className="px-4 py-3 font-bold">Languages</th>
              <th className="px-4 py-3 font-bold">Findings</th>
              <th className="px-4 py-3 font-bold">Cost</th>
              <th className="px-4 py-3 font-bold">Started</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={8} className="px-4 py-8 text-center text-muted text-[13px]">
                  Loading…
                </td>
              </tr>
            ) : runs.length === 0 ? (
              <tr>
                <td colSpan={8} className="px-4 py-8 text-center text-muted text-[13px]">
                  No review runs yet. Trigger one from the Live dashboard.
                </td>
              </tr>
            ) : (
              runs.map((r) => <RunRow key={r.id} run={r} />)
            )}
          </tbody>
        </table>
      </div>

      <div className="flex items-center gap-3 justify-center text-[13px]">
        <button
          className="px-3 py-1.5 rounded-lg border border-border bg-panel text-muted hover:text-[#e6edf6] disabled:opacity-40"
          disabled={page <= 1}
          onClick={() => setPage((p) => p - 1)}
        >
          Prev
        </button>
        <span className="text-muted">
          Page {page} of {pages}
        </span>
        <button
          className="px-3 py-1.5 rounded-lg border border-border bg-panel text-muted hover:text-[#e6edf6] disabled:opacity-40"
          disabled={page >= pages}
          onClick={() => setPage((p) => p + 1)}
        >
          Next
        </button>
      </div>
    </div>
  );
}
