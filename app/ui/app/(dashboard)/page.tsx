"use client";

import { useState } from "react";
import { Bot } from "lucide-react";
import { useReviewStream } from "@/lib/useReviewStream";
import { simulateReview } from "@/lib/api";
import AgentDag from "@/components/AgentDag";
import MetricsPanel from "@/components/MetricsPanel";
import EventLog from "@/components/EventLog";
import ApprovalPanel from "@/components/ApprovalPanel";
import SummaryPanel from "@/components/SummaryPanel";
import Controls from "@/components/Controls";
import LocalRepoPanel from "@/components/LocalRepoPanel";

function Pill({ label, value }: { label: string; value: string }) {
  return (
    <span className="font-mono text-[12px] px-2.5 py-1.5 rounded-full bg-panel border border-border text-muted">
      {label} <b className="text-[#e6edf6]">{value}</b>
    </span>
  );
}

const STATUS_LABEL = {
  idle: "IDLE",
  running: "AGENTS RUNNING",
  complete: "COMPLETE",
  failed: "FAILED",
} as const;

export default function Dashboard() {
  const { state, prId, connect } = useReviewStream();
  const [simulating, setSimulating] = useState(false);

  const prSummary =
    state.stageStatus.summarizer === "completed"
      ? (state.stageMessage.summarizer ?? "")
      : "";

  async function onSimulate() {
    setSimulating(true);
    try {
      const { pr_id } = await simulateReview();
      connect(pr_id);
    } finally {
      setSimulating(false);
    }
  }

  return (
    <div className="min-h-screen">
      <header className="flex items-center gap-4 flex-wrap px-6 py-4 border-b border-border">
        <h1 className="flex items-center gap-2 text-[16px] font-semibold">
          <Bot size={18} /> Multi-Agent Code Review
        </h1>
        <Pill label="PR" value={prId ?? "—"} />
        <Pill label="Status" value={STATUS_LABEL[state.pipelineStatus]} />
        <Pill label="Cost" value={`$${state.cumulativeCost.toFixed(3)}`} />
        <Pill label="Tokens" value={state.cumulativeTokens.toLocaleString()} />
        <div className="flex-1" />
        <Controls onConnect={connect} onSimulate={onSimulate} simulating={simulating} />
      </header>

      <main className="max-w-[1200px] mx-auto px-6 py-6 grid gap-5">
        <LocalRepoPanel onWatch={connect} />

        <section>
          <p className="text-[12px] uppercase tracking-widest text-muted font-bold mb-3">
            Agent Workflow Tracker
          </p>
          <AgentDag stageStatus={state.stageStatus} stageMessage={state.stageMessage} />
        </section>

        {prId && state.awaitingApproval && (
          <ApprovalPanel
            prId={prId}
            onDecided={() => {
              /* stream continues; approval node updates via SSE */
            }}
          />
        )}

        {prSummary && <SummaryPanel summary={prSummary} />}

        <div className="grid gap-5 lg:grid-cols-[2fr_1fr]">
          <EventLog events={state.events} />
          <MetricsPanel state={state} />
        </div>
      </main>
    </div>
  );
}
