"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "@/lib/auth";
import {
  apiAdminCreateUser,
  apiAdminPatchUser,
  apiAdminStats,
  apiAdminUsers,
} from "@/lib/api";
import type { User } from "@/lib/types";

type Stats = {
  users: number;
  runs: number;
  findings: number;
  tokens: number;
  cost_usd: number;
};

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-border bg-panel p-4">
      <p className="text-[11px] uppercase tracking-widest text-muted font-bold">{label}</p>
      <p className="text-2xl font-semibold mt-1">{value}</p>
    </div>
  );
}

export default function AdminPage() {
  const { isAdmin } = useAuth();
  const [stats, setStats] = useState<Stats | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("developer");
  const [creating, setCreating] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [s, u] = await Promise.all([apiAdminStats(), apiAdminUsers()]);
      setStats(s);
      setUsers(u.users);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load admin data.");
    }
  }, []);

  useEffect(() => {
    if (isAdmin) void load();
  }, [isAdmin, load]);

  if (!isAdmin) {
    return (
      <div className="max-w-[820px] mx-auto px-6 py-12 text-center text-muted text-sm">
        Admin privileges are required to view this page.
      </div>
    );
  }

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    setCreating(true);
    setError(null);
    setMsg(null);
    try {
      await apiAdminCreateUser(email, username, password, role);
      setMsg(`User ${username} created.`);
      setEmail("");
      setUsername("");
      setPassword("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create user.");
    } finally {
      setCreating(false);
    }
  }

  async function onPatch(userId: number, patch: { role?: string; is_active?: boolean }) {
    setError(null);
    try {
      await apiAdminPatchUser(userId, patch);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed.");
    }
  }

  return (
    <div className="max-w-[1000px] mx-auto px-6 py-6 grid gap-5">
      <h1 className="flex items-center gap-2 text-[17px] font-semibold">
        <ShieldCheck size={18} /> Admin Console
      </h1>

      {error && (
        <p className="text-[13px] text-[#ef4444] bg-[#ef4444]/10 border border-[#ef4444]/30 rounded-lg px-3 py-2">
          {error}
        </p>
      )}
      {msg && (
        <p className="text-[13px] text-[#22c55e] bg-[#22c55e]/10 border border-[#22c55e]/30 rounded-lg px-3 py-2">
          {msg}
        </p>
      )}

      <div className="grid gap-4 sm:grid-cols-5">
        <StatCard label="Users" value={String(stats?.users ?? "—")} />
        <StatCard label="Review runs" value={String(stats?.runs ?? "—")} />
        <StatCard label="Findings" value={String(stats?.findings ?? "—")} />
        <StatCard label="Tokens" value={(stats?.tokens ?? 0).toLocaleString()} />
        <StatCard label="Cost (USD)" value={`$${(stats?.cost_usd ?? 0).toFixed(3)}`} />
      </div>

      <section className="rounded-xl border border-border bg-panel p-5">
        <p className="text-[12px] uppercase tracking-widest text-muted font-bold mb-4">
          Create user
        </p>
        <form onSubmit={onCreate} className="grid gap-3 sm:grid-cols-[1fr_1fr_1fr_160px_auto]">
          <input
            type="email"
            placeholder="Email"
            className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <input
            placeholder="Username"
            className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
          />
          <input
            type="password"
            placeholder="Password"
            className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <select
            className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
            value={role}
            onChange={(e) => setRole(e.target.value)}
          >
            <option value="developer">developer</option>
            <option value="lead_reviewer">lead_reviewer</option>
            <option value="admin">admin</option>
          </select>
          <button
            type="submit"
            disabled={creating}
            className="bg-[#4f8cff] hover:bg-[#3f7cf0] disabled:opacity-60 text-white font-semibold text-sm px-4 py-2 rounded-lg transition-colors"
          >
            {creating ? "Creating…" : "Create"}
          </button>
        </form>
      </section>

      <section className="rounded-xl border border-border overflow-hidden">
        <table className="w-full text-left">
          <thead className="bg-panel text-[11px] uppercase tracking-widest text-muted">
            <tr>
              <th className="px-4 py-3 font-bold">User</th>
              <th className="px-4 py-3 font-bold">Role</th>
              <th className="px-4 py-3 font-bold">Status</th>
              <th className="px-4 py-3 font-bold">Last login</th>
              <th className="px-4 py-3 font-bold">Actions</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className="border-b border-border/60">
                <td className="px-4 py-3">
                  <div className="text-[13px] font-medium">{u.username}</div>
                  <div className="text-[12px] text-muted font-mono">{u.email}</div>
                </td>
                <td className="px-4 py-3">
                  <select
                    className="bg-panel-2 border border-border rounded-lg px-2 py-1 text-[12px] outline-none"
                    value={u.role}
                    onChange={(e) => onPatch(u.id, { role: e.target.value })}
                  >
                    <option value="developer">developer</option>
                    <option value="lead_reviewer">lead_reviewer</option>
                    <option value="admin">admin</option>
                  </select>
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`text-[11px] font-mono px-2 py-1 rounded-full border ${
                      u.is_active
                        ? "text-[#22c55e] border-[#22c55e]/30 bg-[#22c55e]/10"
                        : "text-[#ef4444] border-[#ef4444]/30 bg-[#ef4444]/10"
                    }`}
                  >
                    {u.is_active ? "active" : "disabled"}
                  </span>
                </td>
                <td className="px-4 py-3 text-[13px] text-muted">
                  {u.last_login_at ? new Date(u.last_login_at).toLocaleString() : "never"}
                </td>
                <td className="px-4 py-3">
                  <button
                    className="text-[12px] font-medium text-[#4f8cff] hover:underline disabled:opacity-40"
                    disabled={users.filter((x) => x.role === "admin" && x.is_active).length <= 1 && u.role === "admin" && u.is_active}
                    onClick={() => onPatch(u.id, { is_active: !u.is_active })}
                  >
                    {u.is_active ? "Disable" : "Enable"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
