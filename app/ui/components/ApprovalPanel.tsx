"use client";

import { useEffect, useState } from "react";
import { Check, Shuffle, X } from "lucide-react";
import type { Finding } from "@/lib/types";
import { getPending, submitDecision } from "@/lib/api";

const SEV_STYLE: Record<Finding["severity"], string> = {
  critical: "bg-red-500/20 text-red-300",
  high: "bg-yellow-500/20 text-yellow-300",
  medium: "bg-blue-500/20 text-blue-300",
  low: "bg-slate-500/20 text-slate-300",
  info: "bg-slate-500/20 text-slate-300",
};

export default function ApprovalPanel({
  prId,
  onDecided,
}: {
  prId: string;
  onDecided: () => void;
}) {
  const [findings, setFindings] = useState<Finding[]>([]);
  const [checked, setChecked] = useState<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    getPending(prId)
      .then((p) => {
        if (!active) return;
        setFindings(p.findings);
        setChecked(new Set(p.findings.map((_, i) => i)));
      })
      .catch(() => void 0);
    return () => {
      active = false;
    };
  }, [prId]);

  const toggle = (i: number) =>
    setChecked((prev) => {
      const next = new Set(prev);
      next.has(i) ? next.delete(i) : next.add(i);
      return next;
    });

  async function decide(kind: "approve" | "reject" | "override") {
    setBusy(true);
    try {
      const opts =
        kind === "override"
          ? { findings: findings.filter((_, i) => checked.has(i)) }
          : {};
      await submitDecision(prId, kind, opts);
      onDecided();
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-xl border border-status-review bg-panel p-4"
      style={{ boxShadow: "0 0 0 1px rgba(234,179,8,.35)" }}>
      <p className="text-[12px] uppercase tracking-widest font-bold mb-1 text-status-review">
        ⏸ Human-in-the-Loop Approval Required
      </p>
      <p className="text-[13px] text-muted mb-3">
        {findings.length} finding(s) awaiting a lead reviewer's sign-off before
        posting to GitHub.
      </p>

      <div className="space-y-2 mb-4">
        {findings.map((f, i) => (
          <label
            key={i}
            className="flex gap-3 items-start p-2.5 rounded-lg border border-border bg-panel2 cursor-pointer"
          >
            <input
              type="checkbox"
              checked={checked.has(i)}
              onChange={() => toggle(i)}
              className="mt-1"
            />
            <span
              className={`text-[10px] font-mono uppercase px-1.5 py-1 rounded ${SEV_STYLE[f.severity]}`}
            >
              {f.severity}
            </span>
            <span className="flex-1 min-w-0">
              <span className="block text-[13px] font-semibold">{f.title}</span>
              <span className="block font-mono text-[11px] text-muted mt-0.5">
                {f.file_path}:{f.line_start}-{f.line_end} · {f.issue_type} · conf{" "}
                {f.confidence_score}
              </span>
            </span>
          </label>
        ))}
      </div>

      <div className="flex gap-2 flex-wrap">
        <button
          disabled={busy}
          onClick={() => decide("approve")}
          className="flex items-center gap-1.5 bg-status-success text-white rounded-lg px-3.5 py-2 text-[13px] font-semibold disabled:opacity-50"
        >
          <Check size={15} /> Approve All
        </button>
        <button
          disabled={busy}
          onClick={() => decide("override")}
          className="flex items-center gap-1.5 bg-panel border border-border rounded-lg px-3.5 py-2 text-[13px] font-semibold disabled:opacity-50"
        >
          <Shuffle size={15} /> Override (post selected)
        </button>
        <button
          disabled={busy}
          onClick={() => decide("reject")}
          className="flex items-center gap-1.5 bg-status-failed text-white rounded-lg px-3.5 py-2 text-[13px] font-semibold disabled:opacity-50"
        >
          <X size={15} /> Reject
        </button>
      </div>
    </section>
  );
}
