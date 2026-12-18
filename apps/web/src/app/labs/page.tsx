"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { FlaskConical, Play } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch, getSavedSession, loginDemoRole } from "@/lib/api";
import type { EvalDatasetRecord, EvalRunRecord } from "@/lib/types";

const VARIANTS = [
  { id: "karma_full", label: "KARMA AI (Proposed)" },
  { id: "baseline_a_manual", label: "Baseline A (Manual)" },
  { id: "baseline_b_form", label: "Baseline B (Form)" },
  { id: "baseline_c_generic_ai", label: "Baseline C (Generic AI)" },
  { id: "ablation_no_speech_repair", label: "Ablation: No Repair" },
  { id: "ablation_no_contradiction", label: "Ablation: No Contradiction" },
  { id: "ablation_no_deterministic", label: "Ablation: No Deterministic" },
];

export default function KarmaLabsPage() {
  const [datasets, setDatasets] = useState<EvalDatasetRecord[]>([]);
  const [runs, setRuns] = useState<EvalRunRecord[]>([]);
  const [selectedRun, setSelectedRun] = useState<EvalRunRecord | null>(null);
  const [running, setRunning] = useState(false);

  const loadLabs = useCallback(async () => {
    const session = getSavedSession();
    if (!session || session.user.role === "worker") {
      try {
        await loginDemoRole("eval@karma-demo.local");
      } catch {
        return;
      }
    }
    try {
      const ds = await apiFetch<{ datasets: EvalDatasetRecord[] }>("/evaluation/datasets");
      const m = await apiFetch<{ runs: EvalRunRecord[] }>("/evaluation/metrics");
      setDatasets(ds.datasets);
      setRuns(m.runs);
      if (m.runs.length > 0 && !selectedRun) {
        const detail = await apiFetch<{ run: EvalRunRecord }>(`/evaluation/runs/${m.runs[m.runs.length - 1].id}`);
        setSelectedRun(detail.run);
      }
    } catch {
      // handled cleanly
    }
  }, [selectedRun]);

  useEffect(() => {
    loadLabs();
  }, [loadLabs]);

  const executeVariant = async (variantId: string) => {
    setRunning(true);
    try {
      const res = await apiFetch<{ run: EvalRunRecord }>("/evaluation/runs", {
        method: "POST",
        body: JSON.stringify({ system_variant: variantId }),
      });
      setSelectedRun(res.run);
      await loadLabs();
    } finally {
      setRunning(false);
    }
  };

  const executeFullSuite = async () => {
    setRunning(true);
    try {
      for (const v of VARIANTS) {
        const res = await apiFetch<{ run: EvalRunRecord }>("/evaluation/runs", {
          method: "POST",
          body: JSON.stringify({ system_variant: v.id }),
        });
        if (v.id === "karma_full") setSelectedRun(res.run);
      }
      await loadLabs();
    } finally {
      setRunning(false);
    }
  };

  // Deduplicate latest run per variant for chart
  const latestByVariant: Record<string, EvalRunRecord> = {};
  for (const r of runs) {
    latestByVariant[r.system_variant] = r;
  }
  const chartData = Object.values(latestByVariant).map((r) => ({
    variant: r.system_variant.replace("ablation_", "abl_").replace("baseline_", "base_"),
    PassRate: Math.round((r.aggregate_metrics?.overall_pass_rate || 0) * 100),
    ContradictionF1: Math.round((r.aggregate_metrics?.contradiction_f1 || 0) * 100),
    EvidenceCov: Math.round((r.aggregate_metrics?.evidence_coverage || 0) * 100),
  }));

  const cm = selectedRun?.aggregate_metrics?.contradiction_confusion_matrix;

  return (
    <AppShell
      title="KARMA Labs — Evaluation & Ablation Laboratory"
      subtitle="Live reproducible benchmarks over 200 synthetic scenarios (no fabricated metrics)"
    >
      <div className="space-y-6">
        {/* Run Controls */}
        <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-heading text-sm font-semibold flex items-center gap-2">
              <FlaskConical className="h-4 w-4 text-[var(--accent-primary)]" />
              {datasets[0]?.name || "KARMA 200-Scenario Permitted Evaluation Dataset"}
            </h2>
            <p className="text-xs text-[var(--text-secondary)]">
              {datasets[0]?.known_limitations || "All displayed metrics originate strictly from persisted evaluation_runs."}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              disabled={running}
              onClick={executeFullSuite}
              className="min-h-[42px] inline-flex items-center gap-2 rounded-lg bg-[var(--accent-primary)] px-4 text-xs font-semibold text-[#080D14] disabled:opacity-50"
            >
              <Play className="h-4 w-4" />
              {running ? "Running Benchmark..." : "Run Full Baselines + Ablations (200 cases each)"}
            </button>
          </div>
        </div>

        {/* Quick Variant Triggers */}
        <div className="flex flex-wrap gap-2">
          {VARIANTS.map((v) => (
            <button
              key={v.id}
              disabled={running}
              onClick={() => executeVariant(v.id)}
              className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs hover:border-[var(--accent-primary)]"
            >
              Run {v.label}
            </button>
          ))}
        </div>

        {chartData.length > 0 ? (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <div className="lg:col-span-8 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4">
              <h3 className="font-heading text-sm font-semibold mb-4">Measured System vs Baseline & Ablation Comparison (%)</h3>
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#263444" />
                    <XAxis dataKey="variant" stroke="#9AA9BA" fontSize={11} />
                    <YAxis stroke="#9AA9BA" fontSize={11} domain={[0, 100]} />
                    <Tooltip contentStyle={{ backgroundColor: "#131E2B", borderColor: "#263444", fontSize: "12px" }} />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Bar dataKey="PassRate" name="Overall Pass %" fill="#32D6BE" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="ContradictionF1" name="Contradiction F1 %" fill="#5B8CFF" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="EvidenceCov" name="Evidence Coverage %" fill="#22C55E" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="lg:col-span-4 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-4">
              <h3 className="font-heading text-sm font-semibold">
                Selected Run: <span className="font-mono-tech text-[var(--accent-primary)]">{selectedRun?.system_variant}</span>
              </h3>
              {selectedRun && (
                <div className="space-y-2 text-xs">
                  <div className="flex justify-between">
                    <span className="text-[var(--text-secondary)]">Cases Evaluated</span>
                    <span className="font-mono-tech">{selectedRun.aggregate_metrics.total_cases}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[var(--text-secondary)]">Field Extraction Accuracy</span>
                    <span className="font-mono-tech">{Math.round(selectedRun.aggregate_metrics.required_field_extraction_accuracy * 100)}%</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[var(--text-secondary)]">Unauthorized Conclusions</span>
                    <StatusBadge
                      label={String(selectedRun.aggregate_metrics.unauthorized_conclusions_count)}
                      variant={selectedRun.aggregate_metrics.unauthorized_conclusions_count === 0 ? "success" : "critical"}
                    />
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[var(--text-secondary)]">Median / P95 Local Pipeline</span>
                    <span className="font-mono-tech">
                      {selectedRun.aggregate_metrics.median_pipeline_latency_ms}ms / {selectedRun.aggregate_metrics.p95_pipeline_latency_ms}ms
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[var(--text-secondary)]">Est. Cost / Task</span>
                    <span className="font-mono-tech">${selectedRun.aggregate_metrics.estimated_cost_per_task_usd}</span>
                  </div>

                  {cm && (
                    <div className="pt-2">
                      <p className="font-semibold mb-1.5">Contradiction Confusion Matrix</p>
                      <div className="grid grid-cols-2 gap-1.5 text-center font-mono-tech text-[11px]">
                        <div className="rounded bg-emerald-500/15 p-2">TP: {cm.tp}</div>
                        <div className="rounded bg-rose-500/15 p-2">FP: {cm.fp}</div>
                        <div className="rounded bg-rose-500/15 p-2">FN: {cm.fn}</div>
                        <div className="rounded bg-emerald-500/15 p-2">TN: {cm.tn}</div>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        ) : (
          <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-8 text-center text-sm text-[var(--text-secondary)]">
            No evaluation runs persisted yet. Click &ldquo;Run Full Baselines + Ablations&rdquo; above to execute the 200-scenario suite and record real metrics.
          </div>
        )}
      </div>
    </AppShell>
  );
}
