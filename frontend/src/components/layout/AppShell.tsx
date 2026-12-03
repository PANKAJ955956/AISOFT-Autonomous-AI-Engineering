"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Bot,
  Code2,
  FolderKanban,
  GitPullRequest,
  LayoutDashboard,
  LogOut,
  Settings,
  ShieldCheck,
  Workflow as WorkflowIcon,
} from "lucide-react";
import { api, getStoredToken, setStoredToken } from "@/lib/api";
import type { User } from "@/lib/types";
import { Button, Card } from "@/components/ui/primitives";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  logout: () => {},
  refreshUser: async () => {},
});

export const useAuth = () => useContext(AuthContext);

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/projects", label: "Project Workspace", icon: FolderKanban },
  { href: "/agents", label: "Live Agents", icon: Bot },
  { href: "/workflows", label: "Workflow Graph", icon: WorkflowIcon },
  { href: "/code", label: "Code Workspace", icon: Code2 },
  { href: "/pull-requests", label: "Pull Requests", icon: GitPullRequest },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [healthInfo, setHealthInfo] = useState<Record<string, unknown> | null>(null);

  // Auth form state
  const [mode, setMode] = useState<"login" | "register">("register");
  const [email, setEmail] = useState("lead@aisoft.dev");
  const [password, setPassword] = useState("EngineerPass123!");
  const [fullName, setFullName] = useState("Principal Engineer");
  const [orgName, setOrgName] = useState("AISOFT Engineering");
  const [authError, setAuthError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const refreshUser = async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await api.me();
      setUser(me);
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUser();
    api.health().then(setHealthInfo).catch(() => {});
  }, []);

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError("");
    setSubmitting(true);
    try {
      const res =
        mode === "register"
          ? await api.register({
              email,
              password,
              full_name: fullName,
              organization_name: orgName,
            })
          : await api.login({ email, password });
      setStoredToken(res.access_token);
      setUser(res.user);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  const logout = () => {
    setStoredToken(null);
    setUser(null);
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-300">
        Loading AISOFT Autonomous Engineering Studio...
      </div>
    );
  }

  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
        <Card className="w-full max-w-md border-slate-800 bg-slate-900">
          <div className="mb-6 flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-600/20 text-indigo-400">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-white">AISOFT Engineering Studio</h1>
              <p className="text-xs text-slate-400">Multi-Agent Autonomous Software Platform</p>
            </div>
          </div>

          <div className="mb-4 grid grid-cols-2 gap-2 rounded-lg bg-slate-950 p-1">
            <button
              type="button"
              onClick={() => setMode("register")}
              className={`rounded-md py-1.5 text-xs font-medium ${
                mode === "register" ? "bg-indigo-600 text-white" : "text-slate-400"
              }`}
            >
              Create Workspace
            </button>
            <button
              type="button"
              onClick={() => setMode("login")}
              className={`rounded-md py-1.5 text-xs font-medium ${
                mode === "login" ? "bg-indigo-600 text-white" : "text-slate-400"
              }`}
            >
              Sign In
            </button>
          </div>

          <form onSubmit={handleAuthSubmit} className="space-y-3">
            {mode === "register" && (
              <>
                <div>
                  <label className="mb-1 block text-xs text-slate-400">Organization Name</label>
                  <input
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                    value={orgName}
                    onChange={(e) => setOrgName(e.target.value)}
                    required
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs text-slate-400">Full Name</label>
                  <input
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>
              </>
            )}
            <div>
              <label className="mb-1 block text-xs text-slate-400">Email</label>
              <input
                type="email"
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Password</label>
              <input
                type="password"
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            {authError && <p className="text-xs text-rose-400">{authError}</p>}
            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "Authenticating..." : mode === "register" ? "Initialize Organization" : "Sign In"}
            </Button>
          </form>
        </Card>
      </div>
    );
  }

  return (
    <AuthContext.Provider value={{ user, loading, logout, refreshUser }}>
      <div className="flex min-h-screen bg-slate-950 text-slate-100">
        <aside className="flex w-64 shrink-0 flex-col border-r border-slate-800/80 bg-slate-900/60">
          <div className="border-b border-slate-800/80 p-5">
            <div className="flex items-center gap-2.5">
              <Activity className="h-6 w-6 text-indigo-400" />
              <div>
                <div className="text-sm font-bold tracking-tight text-white">AISOFT Studio</div>
                <div className="text-[11px] text-slate-400">Autonomous SWE Team</div>
              </div>
            </div>
          </div>

          <nav className="flex-1 space-y-1 p-3">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active =
                item.href === "/" ? pathname === "/" : pathname?.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                    active
                      ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30"
                      : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <div className="border-t border-slate-800/80 p-4 text-xs">
            {healthInfo && (
              <div className="mb-3 space-y-1 rounded-lg bg-slate-950/80 p-2.5 text-[11px] text-slate-400">
                <div className="flex justify-between">
                  <span>LLM Mode:</span>
                  <span className="font-mono text-indigo-300">{String(healthInfo.llm_mode)}</span>
                </div>
                <div className="flex justify-between">
                  <span>Sandbox:</span>
                  <span className="font-mono text-amber-300">{String(healthInfo.sandbox_mode)}</span>
                </div>
              </div>
            )}
            <div className="mb-2 truncate font-medium text-slate-200">{user.full_name}</div>
            <div className="mb-3 truncate text-[11px] text-slate-400">
              {user.email} ({user.role})
            </div>
            <Button variant="secondary" className="w-full py-1.5 text-xs" onClick={logout}>
              <LogOut className="h-3.5 w-3.5" /> Sign Out
            </Button>
          </div>
        </aside>

        <main className="flex-1 overflow-y-auto p-6 lg:p-8">{children}</main>
      </div>
    </AuthContext.Provider>
  );
}
