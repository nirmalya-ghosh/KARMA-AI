"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Activity, Plus, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch, getSavedSession, loginDemoRole } from "@/lib/api";
import type { EscalationRecord, KarmaTask } from "@/lib/types";

interface CommandOverviewResponse {
  metrics: {
    total_tasks: number;
    tasks_in_progress: number;
    submitted_or_review: number;
    open_contradictions: number;
    open_escalations: number;
    total_dossiers: number;
  };
  tasks: KarmaTask[];
  escalations: EscalationRecord[];
}

export default function KarmaCommandPage() {
  const [overview, setOverview] = useState<CommandOverviewResponse | null>(null);
  const [taskCode, setTaskCode] = useState("");
  const [taskTitle, setTaskTitle] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    const session = getSavedSession();
    if (!session || session.user.role === "worker") {
      try {
        await loginDemoRole("supervisor@karma-demo.local");
      } catch {
        return;
      }
    }
    try {
      const res = await apiFetch<CommandOverviewResponse>("/command/overview");
      setOverview(res);
    } catch {
      // handled gracefully
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const createTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!taskCode.trim() || !taskTitle.trim()) return;
    const res = await apiFetch<{ task: KarmaTask }>("/tasks", {
      method: "POST",
      body: JSON.stringify({
        protocol_version_id: "30000000-0000-4000-8000-000000000002",
        task_code: taskCode.trim(),
        title: taskTitle.trim(),
        description: "Assigned via KARMA Command using pinned synthetic-demo v1.0.0 protocol.",
        assigned_worker_id: "10000000-0000-4000-8000-000000000001",
        assigned_reviewer_id: "10000000-0000-4000-8000-000000000002",
      }),
    });
    setMsg(`Created & assigned task ${res.task.task_code}`);
    setTaskCode("");
    setTaskTitle("");
    await loadOverview();
  };

  const m = overview?.metrics;
  const cards = [
    { label: "Total Tasks", value: m?.total_tasks ?? 0 },
    { label: "In Progress", value: m?.tasks_in_progress ?? 0 },
    { label: "Pending Review", value: m?.submitted_or_review ?? 0 },
    { label: "Open Contradictions", value: m?.open_contradictions ?? 0 },
    { label: "Open Escalations", value: m?.open_escalations ?? 0 },
    { label: "Generated Dossiers", value: m?.total_dossiers ?? 0 },
  ];

  return (
    <AppShell
      title="KARMA Command — Operational Intelligence"
      subtitle="Aggregated task metrics, escalations, and protocol-pinned task assignment"
    >
      <div className="space-y-6">
        {msg && <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-300">{msg}</div>}

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
          {cards.map((c) => (
            <div key={c.label} className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4">
              <p className="text-xs text-[var(--text-secondary)]">{c.label}</p>
              <p className="mt-1 font-mono-tech text-2xl font-bold text-[var(--accent-primary)]">{c.value}</p>
            </div>
          ))}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <form onSubmit={createTask} className="lg:col-span-4 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-3">
            <h2 className="font-heading text-sm font-semibold flex items-center gap-2">
              <Plus className="h-4 w-4 text-[var(--accent-primary)]" />
              Assign New Task Instance
            </h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Task instances are pinned immutably to published protocol <span className="font-mono-tech">synthetic-demo v1.0.0</span>.
            </p>
            <input
              required
              value={taskCode}
              onChange={(e) => setTaskCode(e.target.value)}
              placeholder="Task Code (e.g. SYNTH-TASK-002)"
              className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 py-2 text-sm"
            />
            <input
              required
              value={taskTitle}
              onChange={(e) => setTaskTitle(e.target.value)}
              placeholder="Task Title"
              className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="min-h-[44px] w-full rounded-lg bg-[var(--accent-primary)] text-sm font-semibold text-[#080D14]"
            >
              Create & Assign to Worker
            </button>
          </form>

          <div className="lg:col-span-8 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-3">
            <h2 className="font-heading text-sm font-semibold flex items-center gap-2">
              <Activity className="h-4 w-4 text-[var(--accent-secondary)]" />
              Active Tasks & Escalation Monitor
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[var(--border-default)] text-[var(--text-secondary)]">
                  <tr>
                    <th className="py-2 pr-3">Code</th>
                    <th className="py-2 pr-3">Title</th>
                    <th className="py-2 pr-3">Lifecycle State</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-default)]">
                  {(overview?.tasks || []).map((t) => (
                    <tr key={t.id}>
                      <td className="py-2.5 pr-3 font-mono-tech font-semibold">{t.task_code}</td>
                      <td className="py-2.5 pr-3">{t.title}</td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge label={t.lifecycle_state} variant="info" />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {(overview?.escalations || []).length > 0 && (
              <div className="pt-2 space-y-1.5">
                <p className="text-xs font-semibold text-amber-300 flex items-center gap-1.5">
                  <ShieldAlert className="h-4 w-4" /> Authority Boundary Escalations
                </p>
                {overview!.escalations.map((e) => (
                  <div key={e.id} className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2 text-xs">
                    <span className="font-mono-tech font-semibold">{e.reason}</span> — Task {e.task_instance_id.slice(0, 8)}...
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
