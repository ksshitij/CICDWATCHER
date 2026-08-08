"use client";

import { FileText } from "lucide-react";

/**
 * Renders the PR summary produced by the summarizer agent (gemini-2.5-pro).
 * The summary is Markdown; we render it as pre-wrapped text with light emphasis
 * on headings and bullets (no external Markdown dependency).
 */
export default function SummaryPanel({ summary }: { summary: string }) {
  if (!summary) return null;
  return (
    <section className="rounded-xl border border-border bg-panel p-4">
      <p className="flex items-center gap-2 text-[12px] uppercase tracking-widest text-muted font-bold mb-3">
        <FileText size={14} /> PR Summary
      </p>
      <div className="text-[13px] leading-relaxed space-y-1">
        {summary.split("\n").map((line, i) => {
          const trimmed = line.trim();
          if (trimmed.startsWith("## ")) {
            return (
              <p key={i} className="font-semibold text-[#e6edf6] mt-2">
                {trimmed.slice(3)}
              </p>
            );
          }
          if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
            return (
              <p key={i} className="text-muted pl-4">
                • {trimmed.slice(2)}
              </p>
            );
          }
          return trimmed ? (
            <p key={i} className="text-muted">
              {trimmed}
            </p>
          ) : null;
        })}
      </div>
    </section>
  );
}
