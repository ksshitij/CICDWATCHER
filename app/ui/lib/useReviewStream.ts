"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { AgentEvent, Stage, Status } from "./types";
import { streamUrl } from "./api";

export interface StreamState {
  connected: boolean;
  events: AgentEvent[];
  stageStatus: Partial<Record<Stage, Status>>;
  stageMessage: Partial<Record<Stage, string>>;
  cumulativeTokens: number;
  cumulativeCost: number;
  activeModel: string;
  awaitingApproval: boolean;
  pipelineStatus: "idle" | "running" | "complete" | "failed";
}

const INITIAL: StreamState = {
  connected: false,
  events: [],
  stageStatus: {},
  stageMessage: {},
  cumulativeTokens: 0,
  cumulativeCost: 0,
  activeModel: "",
  awaitingApproval: false,
  pipelineStatus: "idle",
};

/**
 * Subscribe to the backend SSE stream for a PR and reduce events into UI state.
 * Returns the state plus a `connect(prId)` starter.
 */
export function useReviewStream() {
  const [state, setState] = useState<StreamState>(INITIAL);
  const [prId, setPrId] = useState<string | null>(null);
  const sourceRef = useRef<EventSource | null>(null);

  const connect = useCallback((id: string) => {
    sourceRef.current?.close();
    setState({ ...INITIAL });
    setPrId(id);
  }, []);

  useEffect(() => {
    if (!prId) return;
    const es = new EventSource(streamUrl(prId));
    sourceRef.current = es;

    es.addEventListener("open", () =>
      setState((s) => ({ ...s, connected: true })),
    );

    es.addEventListener("agent_update", (e: MessageEvent) => {
      const ev: AgentEvent = JSON.parse(e.data);
      setState((s) => {
        const pipelineStatus: StreamState["pipelineStatus"] =
          ev.stage === "pipeline" && ev.status === "done"
            ? "complete"
            : ev.status === "failed"
              ? "failed"
              : s.pipelineStatus === "idle"
                ? "running"
                : s.pipelineStatus;
        return {
          ...s,
          events: [ev, ...s.events].slice(0, 200),
          stageStatus: { ...s.stageStatus, [ev.stage]: ev.status },
          stageMessage: { ...s.stageMessage, [ev.stage]: ev.message },
          cumulativeTokens: ev.cumulative_tokens,
          cumulativeCost: ev.cumulative_cost_usd,
          activeModel: ev.model || s.activeModel,
          awaitingApproval:
            ev.stage === "approval"
              ? ev.status === "human_review"
              : s.awaitingApproval,
          pipelineStatus,
        };
      });
      if (ev.terminal) es.close();
    });

    es.addEventListener("error", () =>
      setState((s) => ({ ...s, connected: false })),
    );

    return () => es.close();
  }, [prId]);

  return { state, prId, connect };
}
