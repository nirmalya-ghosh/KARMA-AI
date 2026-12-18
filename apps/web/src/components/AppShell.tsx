"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Command as CommandIcon,
  FileCheck2,
  FlaskConical,
  GitBranch,
  LogOut,
  Mic,
  Moon,
  Search,
  Sliders,
  Sun,
  Wifi,
  WifiOff,
} from "lucide-react";
import { KarmaLogo } from "./KarmaLogo";
import { AuthSession, getSavedSession, loginDemoRole, saveSession } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/field", label: "KARMA Field", short: "Field", icon: Mic, roles: ["worker", "supervisor", "org_admin", "platform_admin"] },
  { href: "/review", label: "KARMA Review", short: "Review", icon: FileCheck2, roles: ["reviewer", "supervisor", "org_admin", "platform_admin"] },
  { href: "/trace", label: "KARMA Trace", short: "Trace", icon: GitBranch, roles: ["reviewer", "supervisor", "org_admin", "platform_admin", "worker"] },
  { href: "/command", label: "KARMA Command", short: "Command", icon: Activity, roles: ["supervisor", "org_admin", "platform_admin", "reviewer"] },
  { href: "/studio", label: "KARMA Studio", short: "Studio", icon: Sliders, roles: ["org_admin", "platform_admin", "supervisor", "worker", "reviewer"] },
  { href: "/labs", label: "KARMA Labs", short: "Labs", icon: FlaskConical, roles: ["eval_engineer", "supervisor", "org_admin", "platform_admin", "reviewer"] },
];

const DEMO_ACCOUNTS = [
  { email: "worker@karma-demo.local", label: "Worker (Bengali/Code-Mixed)" },
  { email: "reviewer@karma-demo.local", label: "Qualified Reviewer" },
  { email: "supervisor@karma-demo.local", label: "Field Supervisor" },
  { email: "admin@karma-demo.local", label: "Org Admin" },
  { email: "eval@karma-demo.local", label: "Evaluation Engineer" },
];

export function AppShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const [session, setSession] = useState<AuthSession | null>(null);
  const [lightMode, setLightMode] = useState(false);
  const [online, setOnline] = useState(true);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [paletteQuery, setPaletteQuery] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);

  useEffect(() => {
    setSession(getSavedSession());
    setOnline(typeof navigator !== "undefined" ? navigator.onLine : true);
    const onOnline = () => setOnline(true);
    const onOffline = () => setOnline(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);

    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
      } else if (e.key === "Escape") {
        setPaletteOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, []);

  const toggleTheme = () => {
    const next = !lightMode;
    setLightMode(next);
    document.documentElement.classList.toggle("light", next);
  };

  const handleQuickLogin = async (email: string) => {
    setAuthError(null);
    try {
      const s = await loginDemoRole(email);
      setSession(s);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Could not sign in to API");
    }
  };

  const handleLogout = () => {
    saveSession(null);
    setSession(null);
  };

  const filteredCmds = NAV_ITEMS.filter((item) =>
    item.label.toLowerCase().includes(paletteQuery.toLowerCase())
  );

  return (
    <div className="flex min-h-screen flex-col md:flex-row bg-[var(--bg-primary)] text-[var(--text-primary)]">
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex md:w-64 md:flex-col border-r border-[var(--border-default)] bg-[var(--bg-secondary)]">
        <div className="flex h-16 items-center justify-between border-b border-[var(--border-default)] px-4">
          <Link href="/" className="focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-primary)] rounded">
            <KarmaLogo size={30} />
          </Link>
        </div>

        <nav aria-label="Workspace navigation" className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-[var(--bg-elevated)] text-[var(--accent-primary)] border border-[var(--border-default)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-[var(--border-default)] p-3 space-y-3">
          <div className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] p-2.5 text-xs">
            <div className="flex items-center justify-between text-[var(--text-secondary)]">
              <span>Protocol Mode</span>
              <span className="font-mono-tech text-[var(--accent-primary)]">SYNTHETIC</span>
            </div>
            <p className="mt-1 text-[11px] text-[var(--text-secondary)]">
              Not an official EY task pack. Locked to synthetic-demo v1.0.0.
            </p>
          </div>

          {session ? (
            <div className="flex items-center justify-between gap-2 rounded-lg border border-[var(--border-default)] px-3 py-2 text-xs">
              <div className="min-w-0">
                <p className="truncate font-medium text-[var(--text-primary)]">{session.user.full_name}</p>
                <p className="truncate text-[11px] uppercase tracking-wide text-[var(--accent-primary)]">
                  {session.user.role}
                </p>
              </div>
              <button
                onClick={handleLogout}
                title="Sign out"
                aria-label="Sign out"
                className="rounded p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)] hover:text-[var(--text-primary)]"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <div className="space-y-1.5">
              <label htmlFor="demo-role-select" className="block text-[11px] font-medium text-[var(--text-secondary)]">
                Quick Demo Sign-In
              </label>
              <select
                id="demo-role-select"
                defaultValue=""
                onChange={(e) => e.target.value && handleQuickLogin(e.target.value)}
                className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-2.5 py-2 text-xs text-[var(--text-primary)]"
              >
                <option value="" disabled>Select role to sign in...</option>
                {DEMO_ACCOUNTS.map((acc) => (
                  <option key={acc.email} value={acc.email}>{acc.label}</option>
                ))}
              </select>
            </div>
          )}
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex flex-1 flex-col min-w-0 pb-20 md:pb-0">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-4 border-b border-[var(--border-default)] bg-[var(--bg-secondary)]/95 px-4 backdrop-blur md:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <div className="md:hidden">
              <Link href="/">
                <KarmaLogo size={28} compact />
              </Link>
            </div>
            <div className="min-w-0">
              <h1 className="font-heading truncate text-base font-semibold md:text-lg">{title}</h1>
              {subtitle && <p className="truncate text-xs text-[var(--text-secondary)]">{subtitle}</p>}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setPaletteOpen(true)}
              className="hidden sm:inline-flex items-center gap-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            >
              <Search className="h-3.5 w-3.5" />
              <span>Navigate</span>
              <kbd className="rounded border border-[var(--border-default)] px-1 font-mono-tech text-[10px]">Ctrl+K</kbd>
            </button>

            <span
              className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs ${
                online
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
                  : "border-amber-500/30 bg-amber-500/10 text-amber-400"
              }`}
            >
              {online ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
              <span className="hidden sm:inline">{online ? "Online" : "Offline Queue"}</span>
            </span>

            <button
              onClick={toggleTheme}
              aria-label="Toggle light or dark enterprise theme"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            >
              {lightMode ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
            </button>
          </div>
        </header>

        {!session && (
          <div className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-3 md:px-6">
            <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
              <p className="text-amber-200">
                Sign in with a verified role session to run live API workflows, evidence uploads, and dossier generation.
              </p>
              <div className="flex flex-wrap gap-2">
                {DEMO_ACCOUNTS.slice(0, 3).map((acc) => (
                  <button
                    key={acc.email}
                    onClick={() => handleQuickLogin(acc.email)}
                    className="rounded-md border border-amber-400/40 bg-[var(--bg-elevated)] px-2.5 py-1.5 font-medium text-[var(--text-primary)] hover:border-[var(--accent-primary)]"
                  >
                    Sign in: {acc.label}
                  </button>
                ))}
              </div>
            </div>
            {authError && <p className="mt-2 text-xs text-rose-400">{authError}</p>}
          </div>
        )}

        <main className="flex-1 p-4 md:p-6">{children}</main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Mobile workspace navigation"
        className="fixed bottom-0 inset-x-0 z-30 flex items-center justify-around border-t border-[var(--border-default)] bg-[var(--bg-secondary)] py-2 md:hidden"
      >
        {NAV_ITEMS.slice(0, 5).map((item) => {
          const Icon = item.icon;
          const active = pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex min-h-[44px] min-w-[48px] flex-col items-center justify-center gap-0.5 text-[11px] ${
                active ? "text-[var(--accent-primary)] font-semibold" : "text-[var(--text-secondary)]"
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{item.short}</span>
            </Link>
          );
        })}
      </nav>

      {/* Command Palette */}
      {paletteOpen && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 pt-24 p-4" onClick={() => setPaletteOpen(false)}>
          <div
            className="w-full max-w-lg rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] shadow-2xl overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center gap-2 border-b border-[var(--border-default)] px-4 py-3">
              <CommandIcon className="h-4 w-4 text-[var(--accent-primary)]" />
              <input
                autoFocus
                value={paletteQuery}
                onChange={(e) => setPaletteQuery(e.target.value)}
                placeholder="Jump to workspace or documentation..."
                className="w-full bg-transparent text-sm text-[var(--text-primary)] focus:outline-none"
              />
            </div>
            <div className="max-h-72 overflow-y-auto p-2">
              {filteredCmds.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.href}
                    onClick={() => {
                      setPaletteOpen(false);
                      router.push(item.href);
                    }}
                    className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm hover:bg-[var(--bg-elevated)]"
                  >
                    <Icon className="h-4 w-4 text-[var(--accent-primary)]" />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
