"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Bot, LogOut, Settings, ShieldCheck, History, LayoutDashboard } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { apiSystemHealth } from "@/lib/api";

function NavLink({
  href,
  active,
  children,
}: {
  href: string;
  active: boolean;
  children: ReactNode;
}) {
  return (
    <Link
      href={href}
      className={`flex items-center gap-2 px-3 py-2 rounded-lg text-[13px] font-medium transition-colors ${
        active
          ? "bg-[#1c2a44] text-[#e6edf6]"
          : "text-muted hover:text-[#e6edf6] hover:bg-[#131a26]"
      }`}
    >
      {children}
    </Link>
  );
}

export default function DashboardLayout({ children }: { children: ReactNode }) {
  const { user, status, logout, isAdmin } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [health, setHealth] = useState<string | null>(null);

  useEffect(() => {
    if (status !== "authenticated") return;
    apiSystemHealth()
      .then((h) => setHealth(h.status))
      .catch(() => setHealth("unknown"));
  }, [status]);

  useEffect(() => {
    if (status === "unauthenticated") router.replace("/login");
  }, [status, router]);

  if (status === "loading" || status === "unauthenticated") {
    return (
      <div className="min-h-screen flex items-center justify-center text-muted text-sm">
        Loading…
      </div>
    );
  }

  const roleLabel =
    user?.role === "admin"
      ? "Admin"
      : user?.role === "lead_reviewer"
        ? "Lead Reviewer"
        : "Developer";

  return (
    <div className="min-h-screen">
      <header className="flex items-center gap-3 px-6 py-3 border-b border-border sticky top-0 bg-[#0b0f17]/90 backdrop-blur z-10">
        <Link href="/" className="flex items-center gap-2 font-semibold text-[15px]">
          <Bot size={18} className="text-[#4f8cff]" /> Multi-Agent Review
        </Link>
        <nav className="flex items-center gap-1 ml-4">
          <NavLink href="/" active={pathname === "/"}>
            <LayoutDashboard size={15} /> Live
          </NavLink>
          <NavLink href="/history" active={pathname.startsWith("/history")}>
            <History size={15} /> History
          </NavLink>
          {isAdmin && (
            <NavLink href="/admin" active={pathname.startsWith("/admin")}>
              <ShieldCheck size={15} /> Admin
            </NavLink>
          )}
          <NavLink href="/settings" active={pathname.startsWith("/settings")}>
            <Settings size={15} /> Settings
          </NavLink>
        </nav>
        <div className="flex-1" />
        <span
          className={`font-mono text-[11px] px-2.5 py-1 rounded-full border ${
            health === "ok"
              ? "text-[#22c55e] border-[#22c55e]/30 bg-[#22c55e]/10"
              : health === "degraded"
                ? "text-[#eab308] border-[#eab308]/30 bg-[#eab308]/10"
                : "text-muted border-border bg-panel"
          }`}
          title="Backend system health"
        >
          ● {health ?? "…"}
        </span>
        <div className="hidden sm:flex flex-col items-end leading-tight">
          <span className="text-[13px] font-medium">{user?.username}</span>
          <span className="text-[11px] text-muted">{roleLabel}</span>
        </div>
        <button
          onClick={logout}
          title="Sign out"
          className="flex items-center gap-1.5 text-muted hover:text-[#e6edf6] border border-border bg-panel px-3 py-2 rounded-lg text-[12px] font-medium transition-colors"
        >
          <LogOut size={14} /> Logout
        </button>
      </header>
      <main>{children}</main>
    </div>
  );
}
