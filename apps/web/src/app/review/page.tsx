"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Eye, FileText, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { API_BASE, apiFetch, getSavedSession, loginDemoRole } from "@/lib/api";
import type { KarmaTask, ReviewQueueItem, TaskStateResponse } from "@/lib/types";

export default function KarmaReviewPage() {
  const [queue, setQueue] = useState<ReviewQueueItem[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [selectedDossierId, setSelectedDossierId] = useState<string | null>(null);
  const [taskDetail, setTaskDetail] = useState<TaskStateResponse | null>(null);
  const [highlightedEvidenceIds, setHighlightedEvidenceIds] = useState<string[]>([]);
  const [signedUrls, setSignedUrls] = useState<Record<string, string>>({});
  const [rationale, setRationale] = useState("");
  const [outcome, setOutcome] = useState("documentation_accepted");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadTaskDetail = useCallback(async (taskId: string) => {
    const state = await apiFetch<TaskStateResponse>(`/tasks/${taskId}/state`);
    setTaskDetail(state);
    const urls: Record<string, string> = {};
    for (const ev of state.evidence_items || []) {
      try {
        const res = await apiFetch<{ signed_url: string }>(`/evidence/${ev.id}/access-url`);
        urls[ev.id] = `${API_BASE.replace("/api/v1", "")}${res.signed_url}`;
      } catch {
        // skip
      }
    }
    setSignedUrls(urls);
  }, []);

  const bootstrap = useCallback(async () => {
    setErrorMsg(null);
    const session = getSavedSession();
    if (!session || session.user.role === "worker") {
      try {
        await loginDemoRole("reviewer@karma-demo.local");
      } catch {
        return;
      }
    }
    try {
      const q = await apiFetch<{ queue: ReviewQueueItem[] }>("/reviews/queue");
      setQueue(q.queue);
      if (q.queue.length > 0) {
        const first = q.queue[0];
        setSelectedTaskId(first.task.id);
        setSelectedDossierId(first.dossier?.id || null);
        await loadTaskDetail(first.task.id);
      } else {
        const allTasks = await apiFetch<{ tasks: KarmaTask[] }>("/tasks");
        if (allTasks.tasks.length > 0) {
          setSelectedTaskId(allTasks.tasks[0].id);
          await loadTaskDetail(allTasks.tasks[0].id);
        }
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load review queue");
    }
  }, [loadTaskDetail]);

  useEffect(() => {
    bootstrap();
  }, [bootstrap]);

  const submitReviewOutcome = async () => {
    if (!selectedDossierId || !rationale.trim()) {
      setErrorMsg("Generate/submit a dossier and enter human review rationale.");
      return;
    }
    setErrorMsg(null);
    try {
      await apiFetch(`/dossiers/${selectedDossierId}/record-outcome`, {
        method: "POST",
        body: JSON.stringify({ outcome, human_rationale: rationale }),
      });
      setStatusMsg(`Authorized human review recorded: ${outcome}`);
      setRationale("");
      await bootstrap();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to record review outcome");
    }
  };

  return (
    <AppShell
      title="KARMA Review — Three-Panel Expert Verification"
      subtitle="Inspect grounded observations, contradictions, and signed original evidence"
    >
      <div className="space-y-4">
        {errorMsg && <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-300">{errorMsg}</div>}
        {statusMsg && <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-300">{statusMsg}</div>}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          {/* Left Panel: Queue, Checklist & Issues (3 cols) */}
          <section className="lg:col-span-3 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-4">
            <div>
              <h2 className="font-heading text-sm font-semibold">Review Queue ({queue.length})</h2>
              <div className="mt-2 space-y-2">
                {queue.map((item) => (
                  <button
                    key={item.task.id}
                    onClick={() => {
                      setSelectedTaskId(item.task.id);
                      setSelectedDossierId(item.dossier?.id || null);
                      loadTaskDetail(item.task.id);
                    }}
                    className={`w-full rounded-lg border p-2.5 text-left text-xs ${
                      selectedTaskId === item.task.id
                        ? "border-[var(--accent-primary)] bg-[var(--bg-elevated)]"
                        : "border-[var(--border-default)]"
                    }`}
                  >
                    <p className="font-mono-tech font-semibold">{item.task.task_code}</p>
                    <p className="truncate text-[var(--text-secondary)]">{item.task.title}</p>
                    <div className="mt-1.5">
                      <StatusBadge label={item.task.lifecycle_state} variant="info" />
                    </div>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <h3 className="font-heading text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                Checklist Sections
              </h3>
              <div className="mt-2 space-y-1.5">
                {(taskDetail?.protocol?.steps || []).map((s) => (
                  <div key={s.id} className="rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] p-2 text-xs">
                    <p className="font-medium">{s.title}</p>
                    <p className="text-[11px] text-[var(--text-secondary)]">{s.fields.length} field(s)</p>
                  </div>
                ))}
              </div>
            </div>
          </section>

          {/* Center Panel: Observations, Validation, Contradictions & Review Outcome (5 cols) */}
          <section className="lg:col-span-5 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-4">
            <h2 className="font-heading text-sm font-semibold">
              Observations & Deterministic Validation (Click observation to highlight evidence)
            </h2>

            <div className="space-y-2">
              {(taskDetail?.observations || []).map((o) => (
                <button
                  key={o.id}
                  onClick={() => setHighlightedEvidenceIds(o.source_evidence_ids || [])}
                  className="w-full flex items-center justify-between rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 py-2 text-left text-xs hover:border-[var(--accent-secondary)]"
                >
                  <div>
                    <p className="font-mono-tech font-semibold">{o.field_key}</p>
                    <p className="text-[11px] text-[var(--text-secondary)]">
                      {o.observation_origin} · {o.extraction_status}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="font-mono-tech font-bold text-[var(--accent-primary)]">
                      {o.normalized_value} {o.unit || ""}
                    </p>
                    <span className="inline-flex items-center gap-1 text-[10px] text-[var(--accent-secondary)]">
                      <Eye className="h-3 w-3" /> {o.source_evidence_ids?.length || 0} source(s)
                    </span>
                  </div>
                </button>
              ))}
            </div>

            <div className="space-y-2">
              <h3 className="font-heading text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                Validation Rules
              </h3>
              {(taskDetail?.validation?.results || []).map((vr) => (
                <div key={vr.rule_key} className="rounded-lg border border-[var(--border-default)] p-2.5 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-mono-tech font-semibold">{vr.rule_key}</span>
                    <StatusBadge
                      label={vr.result_status}
                      variant={
                        vr.result_status === "passed"
                          ? "success"
                          : vr.result_status === "requires_expert_review"
                          ? "warning"
                          : "critical"
                      }
                    />
                  </div>
                  <p className="text-[var(--text-secondary)]">{vr.explanation}</p>
                </div>
              ))}
            </div>

            {/* Authorized Human Conclusion Box */}
            <div className="rounded-xl border border-[var(--accent-primary)]/40 bg-[var(--bg-elevated)] p-3.5 space-y-3">
              <div className="flex items-center gap-2 text-xs font-semibold text-[var(--accent-primary)]">
                <ShieldAlert className="h-4 w-4" />
                <span>Authorized Human Review Conclusion</span>
              </div>
              <select
                value={outcome}
                onChange={(e) => setOutcome(e.target.value)}
                className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-secondary)] px-3 py-2 text-xs"
              >
                <option value="documentation_accepted">Documentation Accepted</option>
                <option value="clarification_requested">Request Worker Clarification</option>
                <option value="escalated_specialist">Escalate to Specialist Engineer</option>
                <option value="rejected_incomplete">Reject Incomplete Documentation</option>
              </select>
              <textarea
                rows={3}
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                placeholder="Enter authorized human rationale (distinct from AI observations)..."
                className="w-full rounded-lg border border-[var(--border-default)] bg-[var(--bg-secondary)] p-2.5 text-xs"
              />
              <button
                onClick={submitReviewOutcome}
                className="min-h-[42px] inline-flex items-center gap-2 rounded-lg bg-[var(--accent-primary)] px-4 text-xs font-semibold text-[#080D14]"
              >
                <CheckCircle2 className="h-4 w-4" />
                Record Authorized Outcome
              </button>
            </div>
          </section>

          {/* Right Panel: Original Evidence & Signed Media Inspector (4 cols) */}
          <section className="lg:col-span-4 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-3">
            <h2 className="font-heading text-sm font-semibold flex items-center gap-2">
              <FileText className="h-4 w-4 text-[var(--accent-secondary)]" />
              Original Evidence Inspector ({taskDetail?.evidence_items?.length || 0})
            </h2>
            <div className="space-y-3 max-h-[620px] overflow-y-auto">
              {(taskDetail?.evidence_items || []).map((ev) => {
                const isHighlighted = highlightedEvidenceIds.includes(ev.id);
                return (
                  <div
                    key={ev.id}
                    className={`rounded-xl border p-3 text-xs space-y-2 transition-all ${
                      isHighlighted
                        ? "border-[var(--accent-primary)] ring-2 ring-[var(--accent-primary)]/40 bg-[var(--bg-elevated)]"
                        : "border-[var(--border-default)] bg-[var(--bg-elevated)]/60"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono-tech font-semibold uppercase">{ev.source_type}</span>
                      <StatusBadge
                        label={ev.processing_status}
                        variant={ev.processing_status === "completed" ? "success" : "critical"}
                      />
                    </div>
                    <p className="font-mono-tech text-[10px] break-all text-[var(--text-secondary)]">
                      SHA-256: {ev.content_hash}
                    </p>
                    {ev.mime_type?.startsWith("image/") && signedUrls[ev.id] && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={signedUrls[ev.id]}
                        alt={`Evidence ${ev.id}`}
                        className="w-full max-h-48 object-contain rounded-lg border border-[var(--border-default)] bg-black/40"
                      />
                    )}
                    {ev.ocr_text && (
                      <div className="rounded bg-[var(--bg-secondary)] p-2 font-mono-tech text-[11px]">
                        OCR: {ev.ocr_text}
                      </div>
                    )}
                    {ev.quality_indicators?.guidance && (
                      <p className="text-[11px] text-[var(--text-secondary)]">{ev.quality_indicators.guidance}</p>
                    )}
                  </div>
                );
              })}
            </div>
          </section>
        </div>
      </div>
    </AppShell>
  );
}
