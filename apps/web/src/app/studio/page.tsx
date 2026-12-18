"use client";

import React, { useEffect, useState } from "react";
import { Lock, Shield, Sliders } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch, getSavedSession, loginDemoRole } from "@/lib/api";
import type { ProtocolDefinition } from "@/lib/types";

interface ProtocolSummary {
  id: string;
  protocol_key: string;
  title: string;
  source_type: string;
}

interface ProtocolVersionSummary {
  id: string;
  definition: ProtocolDefinition;
}

export default function KarmaStudioPage() {
  const [protocols, setProtocols] = useState<ProtocolSummary[]>([]);
  const [versions, setVersions] = useState<ProtocolVersionSummary[]>([]);

  useEffect(() => {
    (async () => {
      if (!getSavedSession()) {
        try {
          await loginDemoRole("admin@karma-demo.local");
        } catch {
          return;
        }
      }
      try {
        const res = await apiFetch<{ protocols: ProtocolSummary[]; versions: ProtocolVersionSummary[] }>("/protocols");
        setProtocols(res.protocols);
        setVersions(res.versions);
      } catch {
        // handled cleanly
      }
    })();
  }, []);

  const activeVersion = versions[0];
  const def = activeVersion?.definition;

  return (
    <AppShell
      title="KARMA Studio — Restricted Task Protocol Governance"
      subtitle="Version-controlled checklist schemas, deterministic rule DSL, and authority boundaries"
    >
      <div className="space-y-5">
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 flex items-start gap-3 text-xs">
          <Lock className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold text-amber-300">Competition Protocol Lock Active</p>
            <p className="text-[var(--text-secondary)]">
              Ordinary workers cannot modify checklist steps or validation rules. Currently inspecting{" "}
              <span className="font-mono-tech text-[var(--text-primary)]">synthetic-demo v1.0.0</span> (clearly labeled{" "}
              <span className="font-mono-tech">source_type: synthetic</span>; drop-in ready for official organizer task pack).
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-4 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-3">
            <h2 className="font-heading text-sm font-semibold flex items-center gap-2">
              <Sliders className="h-4 w-4 text-[var(--accent-primary)]" />
              Registered Protocols ({protocols.length})
            </h2>
            {protocols.map((p) => (
              <div key={p.id} className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] p-3 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-mono-tech font-semibold">{p.protocol_key}</span>
                  <StatusBadge label={p.source_type} variant="warning" />
                </div>
                <p className="font-medium">{p.title}</p>
              </div>
            ))}
            {def?.authority && (
              <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs space-y-1.5">
                <p className="font-semibold text-rose-300 flex items-center gap-1.5">
                  <Shield className="h-4 w-4" /> Authority Boundaries Enforced
                </p>
                <p className="text-[var(--text-secondary)]">
                  allow_professional_certification: <span className="font-mono-tech text-rose-400">false</span>
                </p>
                <ul className="list-disc pl-4 text-[11px] text-[var(--text-secondary)]">
                  {(def.authority.prohibited_conclusions || []).map((c: string) => (
                    <li key={c}>{c}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          <div className="lg:col-span-8 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-4">
            <h2 className="font-heading text-sm font-semibold">Pinned Protocol Steps & Deterministic Rules</h2>
            {def ? (
              <div className="space-y-4">
                <div className="space-y-2">
                  {(def.steps || []).map((s) => (
                    <div key={s.id} className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] p-3 text-xs space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold">{s.step_order}. {s.title}</span>
                        <span className="font-mono-tech text-[var(--accent-primary)]">{s.id}</span>
                      </div>
                      <p className="text-[var(--text-secondary)]">{s.guidance}</p>
                      <p className="font-mono-tech text-[11px] text-[var(--accent-secondary)]">
                        Fields: {(s.fields || []).map((f) => f.id).join(", ")}
                      </p>
                    </div>
                  ))}
                </div>
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                    Safe Typed Validation Rules
                  </h3>
                  {(def.rules || []).map((r) => (
                    <div key={r.id} className="flex items-center justify-between rounded-lg border border-[var(--border-default)] px-3 py-2 text-xs">
                      <div>
                        <span className="font-mono-tech font-semibold text-[var(--accent-primary)]">{r.id}</span>{" "}
                        <span className="font-mono-tech text-[var(--text-secondary)]">({r.type})</span>
                        <p className="text-[11px] text-[var(--text-secondary)]">{r.description}</p>
                      </div>
                      <StatusBadge label={r.severity} variant={r.severity === "blocking" ? "critical" : "info"} />
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-xs text-[var(--text-secondary)]">Sign in as Org Admin or Supervisor to inspect protocol specifications.</p>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
