"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Bot } from "lucide-react";
import { useAuth } from "@/lib/auth";

export default function SignupPage() {
  const { signup } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await signup(email.trim().toLowerCase(), username.trim(), password);
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Signup failed.");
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
          <h1 className="text-lg font-semibold mb-1">Create your account</h1>
          <p className="text-[13px] text-muted mb-5">
            The first account on a fresh deployment becomes the admin.
          </p>

          <form onSubmit={onSubmit} className="grid gap-4">
            <label className="grid gap-1.5 text-[13px] font-medium">
              Email
              <input
                type="email"
                className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
                required
              />
            </label>
            <label className="grid gap-1.5 text-[13px] font-medium">
              Username
              <input
                className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="username"
                pattern="^[A-Za-z0-9_.-]{3,40}$"
                title="3-40 chars: letters, digits, _ . -"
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
                autoComplete="new-password"
                required
              />
            </label>
            <label className="grid gap-1.5 text-[13px] font-medium">
              Confirm password
              <input
                type="password"
                className="bg-panel-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-[#4f8cff]"
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                autoComplete="new-password"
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
              {submitting ? "Creating account…" : "Create account"}
            </button>
          </form>

          <p className="mt-5 text-center text-[13px] text-muted">
            Already registered?{" "}
            <Link href="/login" className="text-[#4f8cff] hover:underline font-medium">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
