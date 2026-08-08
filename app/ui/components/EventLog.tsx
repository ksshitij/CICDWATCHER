"use client";

import type { AgentEvent } from "@/lib/types";

export default function EventLog({ events }: { events: AgentEvent[] }) {
  return (
    <section className="rounded-xl border border-border bg-panel p-4">
      <p className="text-[12px] uppercase tracking-widest text-muted font-bold mb-3">
        Active Execution Log (SSE)
      </p>
      <div className="font-mono text-[12px] leading-relaxed max-h-[340px] overflow-y-auto">
        {events.length === 0 && (
          <div className="text-muted">Waiting for events…</div>
        )}
        {events.map((ev, i) => (
          <div key={i} className="py-1 border-b border-white/5">
            <span className="text-[#55688a]">
              {new Date(ev.timestamp * 1000).toLocaleTimeString()}
            </span>{" "}
            <b>{ev.stage.replace(/_/g, " ")}</b>
            <span className="text-muted"> · {ev.status}</span>
            {ev.message && (
              <span className="text-muted">
                {" "}
                — {ev.message.length > 140 ? ev.message.slice(0, 140) + "…" : ev.message}
              </span>
            )}
            {ev.total_tokens > 0 && (
              <span className="text-[#55688a]">
                {" "}
                [{ev.total_tokens} tok · ${ev.cost_usd.toFixed(6)}]
              </span>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
