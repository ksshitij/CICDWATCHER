"use client";

import { Activity, Coins, Cpu, Hash } from "lucide-react";
import type { StreamState } from "@/lib/useReviewStream";

function Metric({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="flex items-center justify-between py-2.5 border-b border-border last:border-0">
      <span className="flex items-center gap-2 text-[13px] text-muted">
        {icon}
        {label}
      </span>
      <span className="font-mono font-bold text-[15px]">{value}</span>
    </div>
  );
}

export default function MetricsPanel({ state }: { state: StreamState }) {
  return (
    <section className="rounded-xl border border-border bg-panel p-4">
      <p className="text-[12px] uppercase tracking-widest text-muted font-bold mb-3">
        Langfuse Live Metrics
      </p>
      <Metric
        icon={<Hash size={15} />}
        label="Total Tokens"
        value={state.cumulativeTokens.toLocaleString()}
      />
      <Metric
        icon={<Coins size={15} />}
        label="Total Cost"
        value={`$${state.cumulativeCost.toFixed(6)}`}
      />
      <Metric
        icon={<Cpu size={15} />}
        label="Active Model"
        value={state.activeModel || "—"}
      />
      <Metric
        icon={<Activity size={15} />}
        label="Events"
        value={String(state.events.length)}
      />
    </section>
  );
}
