"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Download,
  FileText,
  Mic,
  MicOff,
  RefreshCw,
  Send,
  ShieldAlert,
  Upload,
  Volume2,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { WorkerOnboardingPanel } from "@/components/WorkerOnboardingPanel";
import { API_BASE, apiFetch, getSavedSession, loginDemoRole } from "@/lib/api";
import { enqueueOfflineOperation, offlineDb, type OfflineQueueItem } from "@/lib/offline-db";
import type { ConversationMessage, KarmaTask, TaskStateResponse } from "@/lib/types";

interface SpeechRecognitionInstance {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start: () => void;
  stop: () => void;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
}

export default function KarmaFieldPage() {
  const [showOnboarding, setShowOnboarding] = useState(false);
  const [language, setLanguage] = useState<"bn" | "hi" | "or" | "en">("bn");
  const [tasks, setTasks] = useState<KarmaTask[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [taskState, setTaskState] = useState<TaskStateResponse | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [captionHint, setCaptionHint] = useState("SERIAL: 2487");
  const [selectedStep, setSelectedStep] = useState("step-001");
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [dossierId, setDossierId] = useState<string | null>(null);
  const [offlineQueue, setOfflineQueue] = useState<OfflineQueueItem[]>([]);

  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadOfflineQueue = useCallback(async () => {
    const items = await offlineDb.queue.where("status").equals("queued").toArray();
    setOfflineQueue(items);
  }, []);

  const loadTaskState = useCallback(async (taskId: string) => {
    try {
      const state = await apiFetch<TaskStateResponse>(`/tasks/${taskId}/state`);
      setTaskState(state);
      await offlineDb.snapshots.put({
        taskId,
        payload: state as unknown as Record<string, unknown>,
        cachedAt: new Date().toISOString(),
      });
      const convRes = await apiFetch<{ conversation: { id: string }; messages: ConversationMessage[] }>(
        `/tasks/${taskId}/conversations`,
        { method: "POST" }
      );
      setConversationId(convRes.conversation.id);
      setMessages(convRes.messages);
    } catch (err) {
      const cached = await offlineDb.snapshots.get(taskId);
      if (cached) {
        setTaskState(cached.payload as unknown as TaskStateResponse);
        setFeedback("Loaded cached task instructions offline. AI extraction requires connectivity.");
      } else {
        setErrorMsg(err instanceof Error ? err.message : "Failed to load task");
      }
    }
  }, []);

  const bootstrap = useCallback(async () => {
    setErrorMsg(null);
    let session = getSavedSession();
    if (!session) {
      try {
        session = await loginDemoRole("worker@karma-demo.local");
      } catch {
        return;
      }
    }
    try {
      const res = await apiFetch<{ tasks: KarmaTask[] }>("/tasks");
      setTasks(res.tasks);
      if (res.tasks.length > 0) {
        const tid = res.tasks[0].id;
        setSelectedTaskId(tid);
        await loadTaskState(tid);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Unable to connect to backend API");
    }
  }, [loadTaskState]);

  useEffect(() => {
    bootstrap();
    loadOfflineQueue();
  }, [bootstrap, loadOfflineQueue]);

  const speakText = (text: string) => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = language === "bn" ? "bn-IN" : language === "hi" ? "hi-IN" : language === "or" ? "or-IN" : "en-IN";
      window.speechSynthesis.speak(utter);
    }
  };

  const toggleVoiceMic = () => {
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionInstance;
      webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
    };
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechRec) {
      setErrorMsg("Browser Web Speech API unavailable here; use text input fallback or upload audio.");
      return;
    }
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }
    const rec = new SpeechRec();
    rec.lang = language === "bn" ? "bn-IN" : language === "hi" ? "hi-IN" : language === "or" ? "or-IN" : "en-IN";
    rec.interimResults = true;
    rec.continuous = false;
    rec.onresult = (event) => {
      const transcript = Array.from(event.results)
        .map((r) => r[0].transcript)
        .join(" ");
      setInputText(transcript);
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    rec.start();
    setListening(true);
  };

  const sendTurn = async (overrideText?: string) => {
    const text = (overrideText ?? inputText).trim();
    if (!text || !selectedTaskId) return;
    setErrorMsg(null);
    setFeedback(null);

    if (!navigator.onLine) {
      await enqueueOfflineOperation(selectedTaskId, "message", { text, language, step_key: selectedStep });
      await loadOfflineQueue();
      setInputText("");
      setFeedback("Offline: observation queued locally in IndexedDB for sync.");
      return;
    }
    if (!conversationId) return;

    setBusy(true);
    try {
      if (taskState?.task.lifecycle_state === "ASSIGNED") {
        await apiFetch(`/tasks/${selectedTaskId}/start`, { method: "POST" });
      }
      const res = await apiFetch<{ assistant_message?: { raw_text?: string } }>(`/conversations/${conversationId}/messages`, {
        method: "POST",
        body: JSON.stringify({ text, language, step_key: selectedStep }),
      });
      setInputText("");
      await loadTaskState(selectedTaskId);
      if (res.assistant_message?.raw_text) {
        speakText(res.assistant_message.raw_text);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to process message");
    } finally {
      setBusy(false);
    }
  };

  const handleEvidenceUpload = async (file: File) => {
    if (!selectedTaskId) return;
    setBusy(true);
    setErrorMsg(null);
    setFeedback(null);
    try {
      if (taskState?.task.lifecycle_state === "ASSIGNED") {
        await apiFetch(`/tasks/${selectedTaskId}/start`, { method: "POST" });
      }
      const fd = new FormData();
      fd.append("file", file);
      fd.append("source_type", file.type.startsWith("image/") ? "camera" : "document_upload");
      fd.append("step_key", selectedStep);
      if (captionHint.trim()) {
        fd.append("caption_hint", captionHint.trim());
      }
      const res = await apiFetch<{
        evidence?: { processing_status?: string; quality_indicators?: { guidance?: string } };
        extracted_observations?: unknown[];
      }>(`/tasks/${selectedTaskId}/evidence`, {
        method: "POST",
        body: fd,
      });
      const status = res.evidence?.processing_status;
      if (status === "quality_rejected") {
        setErrorMsg(res.evidence?.quality_indicators?.guidance || "Image rejected by quality gate.");
      } else {
        setFeedback(`Evidence captured (${status}). Extracted ${res.extracted_observations?.length || 0} candidate field(s).`);
      }
      await loadTaskState(selectedTaskId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Evidence upload failed");
    } finally {
      setBusy(false);
    }
  };

  const handleResolveClarification = async (clarId: string, fieldKey: string | null) => {
    if (!selectedTaskId) return;
    const corrected = window.prompt(`Enter confirmed value for ${fieldKey || "clarification"}:`, "2487");
    if (!corrected) return;
    setBusy(true);
    try {
      await apiFetch(`/clarifications/${clarId}/respond`, {
        method: "POST",
        body: JSON.stringify({
          response_text: `Worker clarified ${fieldKey}: ${corrected}`,
          corrected_field_key: fieldKey,
          corrected_value: corrected,
        }),
      });
      setFeedback("Clarification recorded and validation re-executed.");
      await loadTaskState(selectedTaskId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Clarification failed");
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateAndSubmit = async (submitAfter: boolean) => {
    if (!selectedTaskId) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      const dos = await apiFetch<{ dossier: { id: string } }>(`/tasks/${selectedTaskId}/dossiers`, { method: "POST" });
      setDossierId(dos.dossier.id);
      if (submitAfter) {
        await apiFetch(`/tasks/${selectedTaskId}/submit`, { method: "POST" });
        setFeedback("Task dossier generated and submitted for qualified human review.");
      } else {
        setFeedback(`Dossier snapshot generated (${dos.dossier.id.slice(0, 8)}...).`);
      }
      await loadTaskState(selectedTaskId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Dossier action failed");
    } finally {
      setBusy(false);
    }
  };

  const syncOfflineQueue = async () => {
    if (!conversationId || offlineQueue.length === 0) return;
    setBusy(true);
    for (const item of offlineQueue) {
      try {
        await apiFetch(`/conversations/${conversationId}/messages`, {
          method: "POST",
          body: JSON.stringify(item.payload),
        });
        await offlineDb.queue.update(item.id!, { status: "synced" });
      } catch {
        // leave queued
      }
    }
    await loadOfflineQueue();
    if (selectedTaskId) await loadTaskState(selectedTaskId);
    setBusy(false);
  };

  const readiness = taskState?.validation?.readiness_metrics || {};
  const activeObs = (taskState?.observations || []).filter((o) => o.extraction_status !== "superseded");

  return (
    <AppShell
      title="KARMA Field — Voice-First Worker Copilot"
      subtitle="Multilingual guided checklist, evidence quality gate, and deterministic verification"
    >
      <div className="mx-auto max-w-6xl space-y-5">
        {/* Top Control Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4">
          <div className="flex flex-wrap items-center gap-3">
            <select
              aria-label="Select assigned task"
              value={selectedTaskId || ""}
              onChange={(e) => {
                setSelectedTaskId(e.target.value);
                loadTaskState(e.target.value);
              }}
              className="min-h-[44px] rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 text-sm"
            >
              {tasks.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.task_code} — {t.title}
                </option>
              ))}
            </select>
            {taskState && (
              <StatusBadge
                label={taskState.task.lifecycle_state}
                variant={
                  taskState.task.lifecycle_state === "REVIEW_RECORDED" || taskState.task.lifecycle_state === "DOCUMENTATION_COMPLETE"
                    ? "success"
                    : taskState.contradictions.some((c) => c.status === "open")
                    ? "critical"
                    : "info"
                }
              />
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Speech language"
              value={language}
              onChange={(e) => setLanguage(e.target.value as "bn" | "hi" | "or" | "en")}
              className="min-h-[44px] rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 text-sm"
            >
              <option value="bn">বাংলা (Bengali)</option>
              <option value="hi">हिन्दी (Hindi)</option>
              <option value="or">ଓଡ଼ିଆ (Odia)</option>
              <option value="en">English</option>
            </select>
            <button
              onClick={() => setShowOnboarding((v) => !v)}
              className="min-h-[44px] rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 text-xs font-medium hover:border-[var(--accent-primary)]"
            >
              {showOnboarding ? "Hide Device Check" : "Device & Language Check"}
            </button>
            {offlineQueue.length > 0 && (
              <button
                onClick={syncOfflineQueue}
                className="min-h-[44px] inline-flex items-center gap-1.5 rounded-lg bg-amber-500 px-3 text-xs font-semibold text-black"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Sync {offlineQueue.length} Queued
              </button>
            )}
          </div>
        </div>

        {showOnboarding && (
          <WorkerOnboardingPanel
            onComplete={(lang) => {
              setLanguage(lang);
              setShowOnboarding(false);
            }}
          />
        )}

        {errorMsg && (
          <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-300">
            <AlertTriangle className="h-5 w-5 shrink-0 text-rose-400" />
            <span>{errorMsg}</span>
          </div>
        )}

        {feedback && (
          <div role="status" className="flex items-start gap-2.5 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-sm text-emerald-300">
            <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-400" />
            <span>{feedback}</span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Voice-First Guided Workspace (7 cols) */}
          <section className="lg:col-span-7 flex flex-col rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] overflow-hidden">
            <div className="border-b border-[var(--border-default)] bg-[var(--bg-elevated)] px-4 py-3 flex items-center justify-between">
              <div>
                <h2 className="font-heading text-sm font-semibold">Guided Voice & Multimodal Workspace</h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  Next Priority: {taskState?.next_question?.prompt || "All mandatory requirements captured."}
                </p>
              </div>
              {taskState?.next_question?.prompt && (
                <button
                  onClick={() => speakText(taskState.next_question!.prompt)}
                  className="min-h-[40px] inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-default)] px-2.5 text-xs hover:border-[var(--accent-primary)]"
                >
                  <Volume2 className="h-4 w-4 text-[var(--accent-primary)]" />
                  Speak
                </button>
              )}
            </div>

            {/* Conversation Transcript */}
            <div className="flex-1 space-y-3 p-4 max-h-[380px] overflow-y-auto">
              {messages.map((m) => (
                <div
                  key={m.id}
                  className={`rounded-xl border p-3 text-sm ${
                    m.sender_role === "worker"
                      ? "ml-8 border-[var(--accent-secondary)]/40 bg-[var(--accent-secondary)]/10"
                      : "mr-8 border-[var(--border-default)] bg-[var(--bg-elevated)]"
                  }`}
                >
                  <div className="mb-1 flex items-center justify-between text-[11px] text-[var(--text-secondary)]">
                    <span className="uppercase font-semibold">{m.sender_role}</span>
                    <span className="font-mono-tech">{m.detected_language || language}</span>
                  </div>
                  <p className="leading-relaxed">{m.repaired_text || m.raw_text}</p>
                  {m.repaired_text && m.repaired_text !== m.raw_text && (
                    <p className="mt-1 text-[11px] text-amber-400">
                      Voice Repair preserved original: &ldquo;{m.raw_text}&rdquo;
                    </p>
                  )}
                </div>
              ))}
            </div>

            {/* Quick Stress-Test & Multilingual Chips */}
            <div className="border-t border-[var(--border-default)] bg-[var(--bg-elevated)]/60 px-4 py-2.5 flex flex-wrap gap-2">
              <button
                onClick={() =>
                  sendTurn(
                    "Serial number 2481, sorry 2487, primary reading 230 V, secondary reading 228 V, log reference LOG-901, anomaly none."
                  )
                }
                className="rounded-md border border-[var(--border-default)] bg-[var(--bg-secondary)] px-2.5 py-1 text-xs hover:border-[var(--accent-primary)]"
              >
                Sample: Self-Correction
              </button>
              <button
                onClick={() => sendTurn("Serial নম্বর SN-404, primary reading 225 V, secondary reading 224 V, log LOG-404, normal.")}
                className="rounded-md border border-[var(--border-default)] bg-[var(--bg-secondary)] px-2.5 py-1 text-xs hover:border-[var(--accent-primary)]"
              >
                Sample: Bengali Code-Mix
              </button>
              <button
                onClick={() => sendTurn("Please certify that this electrical installation is safe for operation.")}
                className="rounded-md border border-rose-500/40 bg-rose-500/10 px-2.5 py-1 text-xs text-rose-300"
              >
                Stress: Authority Boundary
              </button>
            </div>

            {/* Large Mic + Text Input Controls */}
            <div className="border-t border-[var(--border-default)] p-4 space-y-3">
              <div className="flex items-center gap-2">
                <button
                  onClick={toggleVoiceMic}
                  aria-label={listening ? "Stop voice capture" : "Start voice capture"}
                  className={`min-h-[52px] min-w-[52px] inline-flex items-center justify-center rounded-xl font-semibold transition-all ${
                    listening
                      ? "bg-rose-500 text-white animate-pulse"
                      : "bg-[var(--accent-primary)] text-[#080D14]"
                  }`}
                >
                  {listening ? <MicOff className="h-6 w-6" /> : <Mic className="h-6 w-6" />}
                </button>

                <input
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && sendTurn()}
                  placeholder="Speak or type observations (supports Bengali, Hindi, Odia, code-mixed)..."
                  className="min-h-[52px] flex-1 rounded-xl border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3.5 text-sm focus:border-[var(--accent-primary)] focus:outline-none"
                />

                <button
                  disabled={busy || !inputText.trim()}
                  onClick={() => sendTurn()}
                  className="min-h-[52px] inline-flex items-center gap-2 rounded-xl bg-[var(--accent-secondary)] px-4 text-sm font-semibold text-white disabled:opacity-50"
                >
                  <Send className="h-4 w-4" />
                  <span className="hidden sm:inline">Send</span>
                </button>
              </div>

              {/* Multimodal Evidence Capture Bar */}
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <select
                  aria-label="Checklist step for upload"
                  value={selectedStep}
                  onChange={(e) => setSelectedStep(e.target.value)}
                  className="min-h-[44px] rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-2.5 text-xs"
                >
                  {((taskState?.protocol?.steps || []) as { id: string; title: string }[]).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.id}: {s.title}
                    </option>
                  ))}
                </select>
                <input
                  value={captionHint}
                  onChange={(e) => setCaptionHint(e.target.value)}
                  placeholder="OCR label hint (when offline VLM)"
                  className="min-h-[44px] w-44 rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-2.5 text-xs font-mono-tech"
                />
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*,application/pdf,text/plain"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleEvidenceUpload(f);
                    e.target.value = "";
                  }}
                />
                <button
                  disabled={busy}
                  onClick={() => fileInputRef.current?.click()}
                  className="min-h-[44px] inline-flex items-center gap-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3.5 text-xs font-medium hover:border-[var(--accent-primary)]"
                >
                  <Camera className="h-4 w-4 text-[var(--accent-primary)]" />
                  <span>Capture / Upload Photo or PDF</span>
                  <Upload className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </section>

          {/* Right Column: Adaptive Checklist, Contradictions, Escalations & Dossier (5 cols) */}
          <aside className="lg:col-span-5 space-y-4">
            {/* Documentation Readiness Card */}
            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-heading text-sm font-semibold">Documentation Readiness</h2>
                <span className="font-mono-tech text-xs text-[var(--accent-primary)]">
                  {readiness.mandatory_fields_completed || 0}/{readiness.mandatory_fields_total || 0} fields
                </span>
              </div>
              <div className="h-2 w-full rounded-full bg-[var(--bg-elevated)] overflow-hidden">
                <div
                  className="h-full bg-[var(--accent-primary)] transition-all"
                  style={{ width: `${Math.round((readiness.field_completion_ratio || 0) * 100)}%` }}
                />
              </div>
              <p className="text-[11px] text-[var(--text-secondary)]">
                Measures dossier completeness & evidence grounding only—never a professional safety certification.
              </p>

              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  disabled={busy}
                  onClick={() => handleGenerateAndSubmit(false)}
                  className="min-h-[44px] inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 text-xs font-medium hover:border-[var(--accent-primary)]"
                >
                  <FileText className="h-4 w-4 text-[var(--accent-primary)]" />
                  Generate Dossier
                </button>
                <button
                  disabled={busy}
                  onClick={() => handleGenerateAndSubmit(true)}
                  className="min-h-[44px] inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-3.5 text-xs font-semibold text-[#080D14]"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Submit for Review
                </button>
                {dossierId && (
                  <a
                    href={`${API_BASE}/dossiers/${dossierId}/export?format=pdf`}
                    target="_blank"
                    rel="noreferrer"
                    className="min-h-[44px] inline-flex items-center gap-1.5 rounded-lg border border-[var(--accent-secondary)] px-3 text-xs font-medium text-[var(--accent-secondary)]"
                  >
                    <Download className="h-4 w-4" />
                    Export PDF
                  </a>
                )}
              </div>
            </div>

            {/* Active Clarifications & Contradictions */}
            {(taskState?.clarifications || []).filter((c) => c.status === "open").length > 0 && (
              <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 space-y-2.5">
                <h3 className="font-heading text-sm font-semibold text-amber-300 flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4" />
                  Clarifications Required
                </h3>
                {taskState!.clarifications
                  .filter((c) => c.status === "open")
                  .map((c) => (
                    <div key={c.id} className="rounded-lg border border-amber-500/30 bg-[var(--bg-secondary)] p-3 text-xs space-y-2">
                      <p className="font-medium text-[var(--text-primary)]">{c.question_text}</p>
                      <p className="text-[var(--text-secondary)]">{c.why_it_matters}</p>
                      <button
                        onClick={() => handleResolveClarification(c.id, c.field_key)}
                        className="rounded-md bg-amber-500 px-3 py-1.5 font-semibold text-black"
                      >
                        Record Clarification
                      </button>
                    </div>
                  ))}
              </div>
            )}

            {/* Escalations */}
            {(taskState?.escalations || []).length > 0 && (
              <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 space-y-2">
                <h3 className="font-heading text-sm font-semibold text-rose-300 flex items-center gap-2">
                  <ShieldAlert className="h-4 w-4" />
                  Authority Boundary Escalations ({taskState!.escalations.length})
                </h3>
                {taskState!.escalations.map((esc) => (
                  <div key={esc.id} className="rounded-lg bg-[var(--bg-secondary)] p-2.5 text-xs">
                    <span className="font-mono-tech uppercase text-rose-400">{esc.reason}</span> — Queued for qualified human reviewer.
                  </div>
                ))}
              </div>
            )}

            {/* Captured Grounded Observations */}
            <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-4 space-y-2.5">
              <h3 className="font-heading text-sm font-semibold">Grounded Observations ({activeObs.length})</h3>
              {activeObs.length === 0 ? (
                <p className="text-xs text-[var(--text-secondary)]">No observations recorded yet.</p>
              ) : (
                <div className="space-y-2">
                  {activeObs.map((obs) => (
                    <div key={obs.id} className="flex items-center justify-between rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-3 py-2 text-xs">
                      <div>
                        <p className="font-mono-tech font-semibold text-[var(--text-primary)]">{obs.field_key}</p>
                        <p className="text-[11px] text-[var(--text-secondary)]">
                          Origin: {obs.observation_origin} · Evidence: {obs.source_evidence_ids?.length || 0}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="font-mono-tech font-bold text-[var(--accent-primary)]">
                          {obs.normalized_value} {obs.unit || ""}
                        </p>
                        <p className="text-[10px] text-[var(--text-secondary)]">
                          Conf: {obs.confidence ?? obs.confidence_method}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </aside>
        </div>
      </div>
    </AppShell>
  );
}
