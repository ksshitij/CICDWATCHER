"use client";

import { useMemo } from "react";
import {
  ReactFlow,
  Background,
  Handle,
  Position,
  type Node,
  type Edge,
  type NodeProps,
} from "@xyflow/react";
import type { Stage, Status } from "@/lib/types";
import { STAGE_LABELS, STAGE_ORDER } from "@/lib/types";

const STATUS_COLOR: Record<Status, string> = {
  pending: "#4b5563",
  running: "#3b82f6",
  completed: "#22c55e",
  failed: "#ef4444",
  skipped: "#4b5563",
  human_review: "#eab308",
  done: "#22c55e",
};

type StageNodeData = { label: string; status: Status; message: string };

function StageNode({ data }: NodeProps<Node<StageNodeData>>) {
  const color = STATUS_COLOR[data.status] ?? "#4b5563";
  const pulse = data.status === "running";
  return (
    <div
      className="rounded-xl border bg-panel px-4 py-3 w-[180px]"
      style={{ borderColor: color, boxShadow: pulse ? `0 0 22px -6px ${color}` : "none" }}
    >
      <Handle type="target" position={Position.Left} style={{ opacity: 0 }} />
      <div className="text-[13px] font-semibold mb-2">{data.label}</div>
      <div className="flex items-center gap-2 text-[11px] font-mono uppercase tracking-wide">
        <span
          className={pulse ? "node-pulse" : ""}
          style={{ width: 9, height: 9, borderRadius: 999, background: color }}
        />
        <span style={{ color }}>{data.status}</span>
      </div>
      {data.message && (
        <div className="text-[11px] text-muted mt-2 truncate" title={data.message}>
          {data.message}
        </div>
      )}
      <Handle type="source" position={Position.Right} style={{ opacity: 0 }} />
    </div>
  );
}

const nodeTypes = { stage: StageNode };

export default function AgentDag({
  stageStatus,
  stageMessage,
}: {
  stageStatus: Partial<Record<Stage, Status>>;
  stageMessage: Partial<Record<Stage, string>>;
}) {
  const { nodes, edges } = useMemo(() => {
    const nodes: Node<StageNodeData>[] = STAGE_ORDER.map((stage, i) => ({
      id: stage,
      type: "stage",
      position: { x: i * 230, y: 0 },
      data: {
        label: STAGE_LABELS[stage],
        status: stageStatus[stage] ?? "pending",
        message: stageMessage[stage] ?? "",
      },
      draggable: false,
      connectable: false,
    }));
    const edges: Edge[] = STAGE_ORDER.slice(0, -1).map((stage, i) => ({
      id: `${stage}->${STAGE_ORDER[i + 1]}`,
      source: stage,
      target: STAGE_ORDER[i + 1],
      animated: stageStatus[STAGE_ORDER[i + 1]] === "running",
      style: { stroke: "#223049" },
    }));
    return { nodes, edges };
  }, [stageStatus, stageMessage]);

  return (
    <div className="h-[220px] rounded-xl border border-border bg-panel2">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.15 }}
        proOptions={{ hideAttribution: true }}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        panOnDrag={false}
        zoomOnScroll={false}
        zoomOnPinch={false}
        preventScrolling={false}
      >
        <Background color="#1b2740" gap={20} />
      </ReactFlow>
    </div>
  );
}
