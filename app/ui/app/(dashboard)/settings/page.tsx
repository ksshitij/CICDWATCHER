"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Settings, Stethoscope } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { apiSystemDoctor, apiSystemHealth } from "@/lib/api";

export default function SettingsPage() {
  const { user, changePassword } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [health, setHealth] = useState<string | null>(null);
  const [doctor, setDoctor] = useState<{
    healthy: boolean;
    mock_mode: boolean;
    checks: { component: string; ok: boolean; mode?: string }[];
    issues: { field: string; hint: string }[];
  } | null>(null);

  useEffect(() => {
    apiSystemHealth()
      .then((h) => setHealth(h.status))
      .catch(() => setHealth("unknown"));
  }, []);

  async function onPassword(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    setErr(null);
    if (next.length < 8) {
      setErr("Password must be at least 8 characters.");
      return;
    }
    if (next !== confirm) {
      setErr("New passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await changePassword(current, next);
      setMsg("Password updated.");
      setCurrent("");
      setNext("");
      setConfirm("");
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Failed to update password.");
    } finally {
      setSubmitting(false);
    }
  }

  async function onDoctor() {
    setErr(null);
    setDoctor(null);
    try {
      setDoctor(await apiSystemDoctor());
    } catch (error) {
      setErr(error instanceof Error ? error.message : "Doctor check failed.");
    }
  }

  return (
    <div className="max-w-[820px] mx-auto px-6 py-6 grid gap-5">
      <h1 className="flex items-center gap-2 text-[17px] font-semibold">
        <Settings size={18} /> Settings
      </h1>

      <section className="rounded-xl border border-border bg-panel p-5 grid gap-1">
        <p className="text-[12px] uppercase tracking-widest text-muted font-bold mb-1">Profile</p>
        <p className="text-sm">Username: <span className="font-mono">{user?.username}</span></p>
        <p className="text-sm">Email: <span className="font-mono">{user?.email}</span></p>
        <p className="text-sm">
          Role:{" "}
          <span className="text-[11px] font-mono px-2 py-0.5 rounded-full border border-[#4f8cff]/40 bg-[#4f8cff]/10 text-[#4f8cff]">
            {user?.role}
          </span>
        </p>
      </section>

      <section className="rounded-xl border border-border bg-panel p-5">
        <p className="text-[12px] uppercase tracking-widest text-muted font-bold mb-4">
          Change password
        </p>
        <form onSubmit={onPassword} className="grid gap-3 max-w-[420px]">
          <input
            type="password"
            placeholder="Current password"
            className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            autoComplete="current-password"
            required
          />
          <input
            type="password"
            placeholder="New password (min 8 chars)"
            className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
            value={next}
            onChange={(e) => setNext(e.target.value)}
            autoComplete="new-password"
            required
            minLength={8}
          />
          <input
            type="password"
            placeholder="Confirm new password"
            className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            autoComplete="new-password"
            required
            minLength={8}
          />
          {msg && <p className="text-[13px] text-[#22c55e]">{msg}</p>}
          {err && <p className="text-[13px] text-[#ef4444]">{err}</p>}
          <button
            type="submit"
            disabled={submitting}
            className="justify-self-start bg-[#4f8cff] hover:bg-[#3f7cf0] disabled:opacity-60 text-white font-semibold text-sm px-4 py-2 rounded-lg transition-colors"
          >
            {submitting ? "Updating…" : "Update password"}
          </button>
        </form>
      </section>

      <section className="rounded-xl border border-border bg-panel p-5">
        <div className="flex items-center gap-3 mb-4">
          <p className="text-[12px] uppercase tracking-widest text-muted font-bold">
            System health
          </p>
          <span
            className={`text-[11px] font-mono px-2 py-0.5 rounded-full border ${
              health === "ok"
                ? "text-[#22c55e] border-[#22c55e]/30 bg-[#22c55e]/10"
                : health === "degraded"
                  ? "text-[#eab308] border-[#eab308]/30 bg-[#eab308]/10"
                  : "text-muted border-border bg-panel"
            }`}
          >
            {health ?? "…"}
          </span>
          <div className="flex-1" />
          <button
            onClick={onDoctor}
            className="flex items-center gap-1.5 text-[13px] font-medium px-3 py-1.5 rounded-lg border border-border bg-panel-2 hover:border-[#4f8cff]"
          >
            <Stethoscope size={14} /> Run doctor check
          </button>
        </div>

        {doctor && (
          <div className="grid gap-2">
            <div className="flex gap-1 flex-wrap">
              {doctor.checks.map((c) => (
                <span
                  key={c.component}
                  className={`text-[11px] font-mono px-2 py-1 rounded-full border ${
                    c.ok
                      ? "text-[#22c55e] border-[#22c55e]/30 bg-[#22c55e]/10"
                      : "text-[#ef4444] border-[#ef4444]/30 bg-[#ef4444]/10"
                  }`}
                >
                  {c.component}: {c.ok ? (c.mode ?? "ok") : "error"}
                </span>
              ))}
            </div>
            {doctor.mock_mode && (
              <p className="text-[13px] text-[#eab308]">
                Offline (mock) mode is on — reviews run with deterministic rules, no API key.
              </p>
            )}
            {doctor.issues.length === 0 ? (
              <p className="text-[13px] text-[#22c55e]">No configuration issues detected.</p>
            ) : (
              <ul className="grid gap-2">
                {doctor.issues.map((i) => (
                  <li
                    key={i.field}
                    className="text-[13px] text-[#ef4444] bg-[#ef4444]/10 border border-[#ef4444]/30 rounded-lg px-3 py-2"
                  >
                    <b>{i.field}</b> — {i.hint}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
