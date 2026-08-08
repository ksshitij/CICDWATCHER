"use client";

import { useState } from "react";
import { Play, Plug } from "lucide-react";

export default function Controls({
  onConnect,
  onSimulate,
  simulating,
}: {
  onConnect: (prId: string) => void;
  onSimulate: () => void;
  simulating: boolean;
}) {
  const [value, setValue] = useState("");

  return (
    <div className="flex gap-2 items-center">
      <input
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder="pr id"
        className="bg-panel2 border border-border rounded-lg px-2.5 py-2 text-[13px] font-mono w-[130px] outline-none focus:border-accent"
      />
      <button
        onClick={() => value.trim() && onConnect(value.trim())}
        className="flex items-center gap-1.5 bg-panel border border-border rounded-lg px-3 py-2 text-[13px] font-semibold"
      >
        <Plug size={15} /> Connect
      </button>
      <button
        onClick={onSimulate}
        disabled={simulating}
        className="flex items-center gap-1.5 bg-accent text-white rounded-lg px-3.5 py-2 text-[13px] font-semibold disabled:opacity-50"
      >
        <Play size={15} /> {simulating ? "Starting…" : "Run Simulation"}
      </button>
    </div>
  );
}
