"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, Clock, ShieldAlert, XCircle } from "lucide-react";

type Variant = "success" | "warning" | "critical" | "info" | "neutral";

const STYLES: Record<Variant, string> = {
  success: "border-emerald-500/40 bg-emerald-500/10 text-emerald-400",
  warning: "border-amber-500/40 bg-amber-500/10 text-amber-400",
  critical: "border-rose-500/40 bg-rose-500/10 text-rose-400",
  info: "border-sky-500/40 bg-sky-500/10 text-sky-400",
  neutral: "border-[var(--border-default)] bg-[var(--bg-elevated)] text-[var(--text-secondary)]",
};

export function StatusBadge({ label, variant = "neutral" }: { label: string; variant?: Variant }) {
  const Icon =
    variant === "success"
      ? CheckCircle2
      : variant === "warning"
      ? AlertTriangle
      : variant === "critical"
      ? XCircle
      : variant === "info"
      ? ShieldAlert
      : Clock;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 text-xs font-medium ${STYLES[variant]}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
