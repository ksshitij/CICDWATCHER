"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Bot } from "lucide-react";
import { useAuth } from "@/lib/auth";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [identity, setIdentity] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(identity.trim(), password);
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center px-6">
      <div className="w-full max-w-[400px]">
        <div className="flex items-center gap-2 justify-center mb-6">
          <Bot size={22} className="text-[#4f8cff]" />
          <span className="text-lg font-semibold">Multi-Agent Code Review</span>
        </div>

        <div className="rounded-2xl border border-border bg-panel p-6">
          <h1 className="text-lg font-semibold mb-1">Welcome back</h1>
          <p className="text-[13px] text-muted mb-5">
            Sign in with your email or username.
          </p>

          <form onSubmit={onSubmit} className="grid gap-4">
            <label className="grid gap-1.5 text-[13px] font-medium">
              Email or username
              <input
                className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
                value={identity}
                onChange={(e) => setIdentity(e.target.value)}
                autoComplete="username"
                autoFocus
                required
              />
            </label>
            <label className="grid gap-1.5 text-[13px] font-medium">
              Password
              <input
                type="password"
                className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
            </label>

            {error && (
              <p className="text-[13px] text-[#ef4444] bg-[#ef4444]/10 border border-[#ef4444]/30 rounded-lg px-3 py-2">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="bg-[#4f8cff] hover:bg-[#3f7cf0] disabled:opacity-60 text-white font-semibold text-sm py-2.5 rounded-lg transition-colors"
            >
              {submitting ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <p className="mt-5 text-center text-[13px] text-muted">
            No account?{" "}
            <Link href="/signup" className="text-[#4f8cff] hover:underline font-medium">
              Create one
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
