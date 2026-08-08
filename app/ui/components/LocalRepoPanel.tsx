"use client";

import { useCallback, useEffect, useState } from "react";
import { FolderGit2, RefreshCw, Radio, ScanLine } from "lucide-react";
import { apiLocalScan, apiLocalStatus, type LocalRepoStatus } from "@/lib/api";

/**
 * Local repository watcher panel. Shows what the backend is watching on disk,
 * the most recent commits it has reviewed, and lets you trigger a scan now or
 * open a commit's live agent stream in the DAG below.
 */
export default function LocalRepoPanel({
  onWatch,
}: {
  onWatch: (prId: string) => void;
}) {
  const [status, setStatus] = useState<LocalRepoStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setStatus(await apiLocalStatus());
      setErr(null);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to load local repo status.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const t = setInterval(() => void load(), 10000);
    return () => clearInterval(t);
  }, [load]);

  async function onScan() {
    setScanning(true);
    setNotice(null);
    setErr(null);
    try {
      const r = await apiLocalScan();
      setNotice(
        r.dispatched > 0
          ? `Dispatched ${r.dispatched} commit(s): ${r.shas.join(", ")} — watch them live below.`
          : "No new commits to review.",
      );
      await load();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Scan failed.");
    } finally {
      setScanning(false);
    }
  }

  if (loading) return null;

  return (
    <section className="rounded-xl border border-border bg-panel p-5 grid gap-3">
      <div className="flex items-center gap-2 flex-wrap">
        <FolderGit2 size={16} />
        <p className="text-[12px] uppercase tracking-widest text-muted font-bold">
          Local repository watcher
        </p>
        {status?.configured && status?.available ? (
          <span className="text-[11px] font-mono px-2 py-0.5 rounded-full border border-[#22c55e]/30 bg-[#22c55e]/10 text-[#22c55e]">
            ● watching
          </span>
        ) : (
          <span className="text-[11px] font-mono px-2 py-0.5 rounded-full border border-border bg-panel-2 text-muted">
            off
          </span>
        )}
        <div className="flex-1" />
        <button
          onClick={onScan}
          disabled={!status?.configured || scanning}
          className="flex items-center gap-1.5 text-[13px] font-medium px-3 py-1.5 rounded-lg border border-border bg-panel-2 hover:border-[#4f8cff] disabled:opacity-50"
        >
          {scanning ? <RefreshCw size={14} className="animate-spin" /> : <ScanLine size={14} />}
          Scan now
        </button>
      </div>

      {!status?.configured ? (
        <p className="text-[13px] text-muted">
          Not configured. Set <code className="font-mono text-[#e6edf6]">LOCAL_REPO_PATH</code> in
          app/.env to watch a git repository on disk.
        </p>
      ) : !status?.available ? (
        <p className="text-[13px] text-[#ef4444]">
          <code className="font-mono">{status.repo_path}</code> is not a git repository.
        </p>
      ) : (
        <>
          <div className="flex gap-2 flex-wrap text-[13px]">
            <span className="font-mono text-[12px] px-2 py-1 rounded-lg bg-panel-2 border border-border">
              {status.repo_name}
            </span>
            <span className="font-mono text-[12px] px-2 py-1 rounded-lg bg-panel-2 border border-border">
              {status.branch ?? "?"}
            </span>
            <span className="font-mono text-[12px] px-2 py-1 rounded-lg bg-panel-2 border border-border text-muted">
              {status.processed_count} reviewed
            </span>
            {typeof status.pending_count === "number" && status.pending_count > 0 && (
              <span className="font-mono text-[12px] px-2 py-1 rounded-lg border border-[#eab308]/30 bg-[#eab308]/10 text-[#eab308]">
                {status.pending_count} in flight
              </span>
            )}
          </div>

          <p className="text-[12px] text-muted font-mono break-all">
            {status.repo_path}
          </p>

          {err && (
            <p className="text-[13px] text-[#ef4444] bg-[#ef4444]/10 border border-[#ef4444]/30 rounded-lg px-3 py-2">
              {err}
            </p>
          )}
          {notice && (
            <p className="text-[13px] text-[#22c55e] bg-[#22c55e]/10 border border-[#22c55e]/30 rounded-lg px-3 py-2">
              {notice}
            </p>
          )}

          {(status.recent ?? []).length > 0 && (
            <div className="rounded-lg border border-border bg-panel-2 overflow-hidden">
              <table className="w-full text-left">
                <thead className="text-[11px] uppercase tracking-widest text-muted">
                  <tr>
                    <th className="px-3 py-2 font-bold">Commit</th>
                    <th className="px-3 py-2 font-bold">Message</th>
                    <th className="px-3 py-2 font-bold">Author</th>
                    <th className="px-3 py-2 font-bold" />
                  </tr>
                </thead>
                <tbody>
                  {(status.recent ?? []).map((r) => (
                    <tr key={r.sha} className="border-t border-border/60">
                      <td className="px-3 py-2 font-mono text-[12px] text-[#4f8cff]">{r.sha}</td>
                      <td className="px-3 py-2 text-[13px] max-w-[340px] truncate">{r.title}</td>
                      <td className="px-3 py-2 text-[13px] text-muted">{r.author ?? "—"}</td>
                      <td className="px-3 py-2 text-right">
                        <button
                          onClick={() => onWatch(r.pr_id)}
                          className="inline-flex items-center gap-1 text-[12px] font-medium px-2 py-1 rounded-md border border-border bg-panel hover:border-[#4f8cff]"
                        >
                          <Radio size={12} /> Watch
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}
