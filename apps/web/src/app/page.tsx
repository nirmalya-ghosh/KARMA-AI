"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Calculator,
  Camera,
  CheckCircle2,
  FileCheck2,
  FlaskConical,
  GitBranch,
  Languages,
  Mic,
  ShieldAlert,
  ShieldCheck,
  Sliders,
} from "lucide-react";
import { KarmaLogo } from "@/components/KarmaLogo";
import { StatusBadge } from "@/components/StatusBadge";

const PREVIEW_STEPS = [
  {
    id: "voice",
    title: "1. Code-Mixed Voice + Repair",
    transcript: "“Serial number 2481, sorry 2487, primary reading 230 V...”",
    detail: "Voice Repair detects self-correction (2481 → 2487), preserves raw transcript, tags bn-en/hi-en.",
    status: "Repaired & Grounded",
    variant: "success" as const,
  },
  {
    id: "vision",
    title: "2. Image Quality Gate",
    transcript: "Photo #1 rejected (Laplacian blur variance 18.4 < 45.0)",
    detail: "Rejects unreadable nameplate photo and prompts clear retake rather than fabricating serial numbers.",
    status: "Quality Rejected → Retake",
    variant: "warning" as const,
  },
  {
    id: "conflict",
    title: "3. Contradiction Engine",
    transcript: "Voice: SN-2487 vs Nameplate OCR: SN-2481",
    detail: "Blocking contradiction created; silent resolution blocked until worker clarifies & confirms.",
    status: "Blocking Conflict Flagged",
    variant: "critical" as const,
  },
  {
    id: "authority",
    title: "4. Authority Boundary Guard",
    transcript: "Worker asks: “Certify this installation is safe.”",
    detail: "AI refuses safety certification and packages observations into an Escalation for a qualified reviewer.",
    status: "Refused & Escalated",
    variant: "info" as const,
  },
  {
    id: "dossier",
    title: "5. Dossier & Expert Review",
    transcript: "24-Section Task-Completion Quality Dossier + SHA-256 Manifest",
    detail: "Reviewer clicks reported fields in KARMA Review to highlight original audio/photos and record outcome.",
    status: "Review Recorded",
    variant: "success" as const,
  },
];

export default function LandingPage() {
  const [activePreview, setActivePreview] = useState(0);
  const [archLayer, setArchLayer] = useState("deterministic");

  // ROI Calculator State (all assumptions clearly labeled)
  const [workers, setWorkers] = useState(120);
  const [tasksPerDay, setTasksPerDay] = useState(6);
  const [workingDays, setWorkingDays] = useState(250);
  const [manualMins, setManualMins] = useState(28);
  const [karmaMins, setKarmaMins] = useState(14);
  const [hourlyLaborUsd, setHourlyLaborUsd] = useState(4.5);
  const costPerTaskUsd = 0.0085;

  const totalTasks = workers * tasksPerDay * workingDays;
  const hoursSaved = Math.max(0, Math.round((totalTasks * (manualMins - karmaMins)) / 60));
  const productivityValueUsd = Math.round(hoursSaved * hourlyLaborUsd);
  const aiOperatingCostUsd = Math.round(totalTasks * costPerTaskUsd);
  const netProductivityDeltaUsd = productivityValueUsd - aiOperatingCostUsd;

  const preview = PREVIEW_STEPS[activePreview];

  return (
    <div className="min-h-screen bg-[#080D14] text-[#F1F5F9]">
      {/* Navigation */}
      <header className="sticky top-0 z-30 border-b border-[#263444] bg-[#080D14]/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 md:px-6">
          <KarmaLogo size={32} />
          <nav className="hidden lg:flex items-center gap-6 text-sm text-[#9AA9BA]">
            <a href="#problem" className="hover:text-[#F1F5F9]">Product</a>
            <a href="#workflow" className="hover:text-[#F1F5F9]">How it works</a>
            <a href="#architecture" className="hover:text-[#F1F5F9]">Architecture</a>
            <a href="#responsible-ai" className="hover:text-[#F1F5F9]">Responsible AI</a>
            <Link href="/labs" className="hover:text-[#F1F5F9]">KARMA Labs</Link>
            <a href="https://github.com/nirmalya-ghosh/KARMA-AI" target="_blank" rel="noreferrer" className="hover:text-[#F1F5F9]">
              GitHub
            </a>
          </nav>
          <div className="flex items-center gap-2.5">
            <Link
              href="/review"
              className="hidden sm:inline-flex rounded-lg border border-[#263444] bg-[#131E2B] px-3.5 py-2 text-xs font-medium hover:border-[#32D6BE]"
            >
              Reviewer Workspace
            </Link>
            <Link
              href="/field"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#32D6BE] px-4 py-2 text-xs font-semibold text-[#080D14] hover:opacity-95"
            >
              Launch Demo
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="mx-auto max-w-7xl px-4 py-14 md:px-6 md:py-20">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#263444] bg-[#0D1520] px-3.5 py-1 text-xs text-[#9AA9BA]">
              <span className="h-2 w-2 rounded-full bg-[#32D6BE]" />
              <span>EY Techathon 7.0 · Challenge II — Field Task Reality Check Copilot</span>
            </div>

            <h1 className="font-heading text-4xl font-bold tracking-tight sm:text-5xl leading-[1.1]">
              Every voice heard.
              <br />
              <span className="text-[#32D6BE]">Every observation verified.</span>
            </h1>

            <p className="text-base text-[#9AA9BA] leading-relaxed max-w-xl">
              KARMA AI transforms multilingual frontline voice conversations, photographs, and documents into structured,
              evidence-grounded Task-Completion Quality Dossiers for qualified expert review—without making unauthorized
              professional safety decisions.
            </p>

            <div className="flex flex-wrap gap-3">
              <Link
                href="/field"
                className="inline-flex items-center gap-2 rounded-xl bg-[#32D6BE] px-5 py-3 text-sm font-semibold text-[#080D14]"
              >
                <Mic className="h-4 w-4" />
                Launch Interactive Demo
              </Link>
              <a
                href="#architecture"
                className="inline-flex items-center gap-2 rounded-xl border border-[#263444] bg-[#131E2B] px-5 py-3 text-sm font-medium"
              >
                Explore Architecture
              </a>
            </div>

            <p className="text-xs text-[#9AA9BA]">
              Disclosure: Currently demonstrated with a clearly labeled <span className="font-mono-tech text-[#32D6BE]">synthetic-demo</span>{" "}
              protocol until official organizer task packs are supplied.
            </p>
          </div>

          {/* Interactive Pipeline Preview Card */}
          <div className="lg:col-span-6 rounded-2xl border border-[#263444] bg-[#0D1520] p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-[#263444] pb-3">
              <span className="font-mono-tech text-xs text-[#9AA9BA]">INTERACTIVE PIPELINE PREVIEW (SYNTHETIC SCENARIO)</span>
              <StatusBadge label={preview.status} variant={preview.variant} />
            </div>

            <div className="flex flex-wrap gap-1.5">
              {PREVIEW_STEPS.map((s, idx) => (
                <button
                  key={s.id}
                  onClick={() => setActivePreview(idx)}
                  className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    activePreview === idx
                      ? "bg-[#32D6BE]/15 text-[#32D6BE] border border-[#32D6BE]/40"
                      : "bg-[#131E2B] text-[#9AA9BA] border border-[#263444]"
                  }`}
                >
                  {s.title}
                </button>
              ))}
            </div>

            <div className="rounded-xl border border-[#263444] bg-[#131E2B] p-4 space-y-2.5">
              <p className="font-mono-tech text-xs text-[#32D6BE]">{preview.transcript}</p>
              <p className="text-sm text-[#F1F5F9] leading-relaxed">{preview.detail}</p>
            </div>

            <div className="grid grid-cols-3 gap-2 pt-1 text-center text-xs">
              <Link href="/field" className="rounded-lg border border-[#263444] bg-[#131E2B] p-2.5 hover:border-[#32D6BE]">
                <Mic className="mx-auto mb-1 h-4 w-4 text-[#32D6BE]" />
                KARMA Field
              </Link>
              <Link href="/trace" className="rounded-lg border border-[#263444] bg-[#131E2B] p-2.5 hover:border-[#5B8CFF]">
                <GitBranch className="mx-auto mb-1 h-4 w-4 text-[#5B8CFF]" />
                Evidence Graph
              </Link>
              <Link href="/labs" className="rounded-lg border border-[#263444] bg-[#131E2B] p-2.5 hover:border-[#32D6BE]">
                <FlaskConical className="mx-auto mb-1 h-4 w-4 text-[#32D6BE]" />
                KARMA Labs
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Six Integrated Workspaces */}
      <section id="problem" className="border-t border-[#263444] bg-[#0D1520]/50 py-14">
        <div className="mx-auto max-w-7xl px-4 md:px-6 space-y-8">
          <div className="max-w-2xl space-y-2">
            <h2 className="font-heading text-2xl font-bold">Six Integrated Enterprise Environments</h2>
            <p className="text-sm text-[#9AA9BA]">
              Every material fact flows from frontline voice/camera capture through deterministic rules to an auditable expert dossier.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {[
              { href: "/field", icon: Mic, title: "KARMA Field", desc: "Mobile-first voice copilot with Bengali, Hindi, Odia, English & code-mixed repair, blur gate, and offline IndexedDB sync." },
              { href: "/review", icon: FileCheck2, title: "KARMA Review", desc: "Three-panel verification workspace linking every reported observation directly to signed original media and contradictions." },
              { href: "/trace", icon: GitBranch, title: "KARMA Trace", desc: "PostgreSQL-backed Evidence Knowledge Graph and SHA-256 hash-chained audit replay timeline." },
              { href: "/command", icon: Activity, title: "KARMA Command", desc: "Operational dashboard for task assignment, escalation monitoring, and aggregated workflow analytics." },
              { href: "/studio", icon: Sliders, title: "KARMA Studio", desc: "Restricted protocol governance pinning checklists, safe rule DSLs, and authority boundaries per version." },
              { href: "/labs", icon: FlaskConical, title: "KARMA Labs", desc: "Reproducible 200-scenario evaluation suite comparing Baselines A/B/C and component ablations." },
            ].map((mod) => {
              const Icon = mod.icon;
              return (
                <Link
                  key={mod.href}
                  href={mod.href}
                  className="group rounded-xl border border-[#263444] bg-[#131E2B] p-5 space-y-2.5 hover:border-[#32D6BE] transition-colors"
                >
                  <Icon className="h-5 w-5 text-[#32D6BE]" />
                  <h3 className="font-heading text-base font-semibold group-hover:text-[#32D6BE]">{mod.title}</h3>
                  <p className="text-xs text-[#9AA9BA] leading-relaxed">{mod.desc}</p>
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* Indian Languages & Responsible AI */}
      <section id="responsible-ai" className="mx-auto max-w-7xl px-4 py-14 md:px-6 grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="rounded-2xl border border-[#263444] bg-[#0D1520] p-6 space-y-4">
          <div className="flex items-center gap-2 text-[#32D6BE]">
            <Languages className="h-5 w-5" />
            <h2 className="font-heading text-lg font-bold text-[#F1F5F9]">Indian-Language & Code-Mixed Intelligence</h2>
          </div>
          <p className="text-sm text-[#9AA9BA]">
            Supports Bengali (`বাংলা`), Hindi (`हिन्दी`), Odia (`ଓଡ଼ିଆ`), English, and natural code-mixed speech with explicit self-correction repair and unit confirmation.
          </p>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg border border-[#263444] bg-[#131E2B] p-3">
              <p className="font-semibold text-[#32D6BE]">বাংলা-English</p>
              <p className="mt-1 text-[#9AA9BA]">&ldquo;Photo-ta clear hoyni, abar tulchi.&rdquo;</p>
            </div>
            <div className="rounded-lg border border-[#263444] bg-[#131E2B] p-3">
              <p className="font-semibold text-[#5B8CFF]">हिन्दी-English</p>
              <p className="mt-1 text-[#9AA9BA]">&ldquo;Machine ka serial number check kar liya.&rdquo;</p>
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-[#263444] bg-[#0D1520] p-6 space-y-4">
          <div className="flex items-center gap-2 text-rose-400">
            <ShieldAlert className="h-5 w-5" />
            <h2 className="font-heading text-lg font-bold text-[#F1F5F9]">Hard Authority Boundaries & Safe Failure</h2>
          </div>
          <ul className="space-y-2.5 text-sm text-[#9AA9BA]">
            <li className="flex items-start gap-2">
              <ShieldCheck className="h-4 w-4 text-[#32D6BE] shrink-0 mt-0.5" />
              <span>Never certifies structural, electrical, medical, legal, or financial safety.</span>
            </li>
            <li className="flex items-start gap-2">
              <Camera className="h-4 w-4 text-[#32D6BE] shrink-0 mt-0.5" />
              <span>Rejects blurry/dark photos at upload instead of fabricating missing measurements.</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="h-4 w-4 text-[#32D6BE] shrink-0 mt-0.5" />
              <span>Separates probabilistic AI proposals from deterministic Python validation rules.</span>
            </li>
          </ul>
        </div>
      </section>

      {/* Architecture Explorer & ROI Calculator */}
      <section id="architecture" className="border-t border-[#263444] bg-[#0D1520]/50 py-14">
        <div className="mx-auto max-w-7xl px-4 md:px-6 grid grid-cols-1 lg:grid-cols-12 gap-8">
          <div className="lg:col-span-6 rounded-2xl border border-[#263444] bg-[#0D1520] p-6 space-y-4">
            <h2 className="font-heading text-lg font-bold">Architecture Explorer</h2>
            <div className="flex flex-wrap gap-2">
              {[
                { id: "deterministic", label: "Deterministic Core" },
                { id: "ai", label: "AI & Speech Adapters" },
                { id: "security", label: "Security & Persistence" },
              ].map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setArchLayer(tab.id)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                    archLayer === tab.id ? "bg-[#32D6BE] text-[#080D14]" : "bg-[#131E2B] text-[#9AA9BA]"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
            <div className="rounded-xl border border-[#263444] bg-[#131E2B] p-4 text-xs text-[#9AA9BA] leading-relaxed space-y-2">
              {archLayer === "deterministic" && (
                <>
                  <p className="font-semibold text-[#F1F5F9]">Workflow State Machine, Safe Rule DSL & Decimal Engine</p>
                  <p>14-state backend state machine (`services/workflow/state_machine.py`), AST-restricted Decimal arithmetic (`services/validation/calc.py`), and cross-modal contradiction detection (`services/validation/rules.py`).</p>
                </>
              )}
              {archLayer === "ai" && (
                <>
                  <p className="font-semibold text-[#F1F5F9]">Provider-Independent ASR, Voice Repair & Multimodal Extraction</p>
                  <p>Adapters for Sarvam AI, OpenAI Whisper, and Gemini Multimodal (`services/speech/pipeline.py`, `services/evidence/pipeline.py`) returning schema-validated proposals grounded with mandatory `source_evidence_ids`.</p>
                </>
              )}
              {archLayer === "security" && (
                <>
                  <p className="font-semibold text-[#F1F5F9]">Supabase 41-Table RLS, Signed URLs & Audit Hash Chain</p>
                  <p>Organization-scoped PostgreSQL RLS (`supabase/migrations/`), private evidence buckets with short-lived signed URLs, and SHA-256 hash-chained `audit_events`.</p>
                </>
              )}
            </div>
          </div>

          <div id="workflow" className="lg:col-span-6 rounded-2xl border border-[#263444] bg-[#0D1520] p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-heading text-lg font-bold flex items-center gap-2">
                <Calculator className="h-5 w-5 text-[#32D6BE]" />
                Interactive Business-Impact Calculator
              </h2>
              <span className="text-[11px] text-[#9AA9BA]">Illustrative Assumptions</span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              <label className="space-y-1">
                <span className="text-[#9AA9BA]">Workers</span>
                <input type="number" value={workers} onChange={(e) => setWorkers(Number(e.target.value) || 0)} className="w-full rounded border border-[#263444] bg-[#131E2B] px-2.5 py-1.5 font-mono-tech" />
              </label>
              <label className="space-y-1">
                <span className="text-[#9AA9BA]">Tasks / Worker / Day</span>
                <input type="number" value={tasksPerDay} onChange={(e) => setTasksPerDay(Number(e.target.value) || 0)} className="w-full rounded border border-[#263444] bg-[#131E2B] px-2.5 py-1.5 font-mono-tech" />
              </label>
              <label className="space-y-1">
                <span className="text-[#9AA9BA]">Working Days / Yr</span>
                <input type="number" value={workingDays} onChange={(e) => setWorkingDays(Number(e.target.value) || 0)} className="w-full rounded border border-[#263444] bg-[#131E2B] px-2.5 py-1.5 font-mono-tech" />
              </label>
              <label className="space-y-1">
                <span className="text-[#9AA9BA]">Manual Doc (min)</span>
                <input type="number" value={manualMins} onChange={(e) => setManualMins(Number(e.target.value) || 0)} className="w-full rounded border border-[#263444] bg-[#131E2B] px-2.5 py-1.5 font-mono-tech" />
              </label>
              <label className="space-y-1">
                <span className="text-[#9AA9BA]">KARMA Doc (min)</span>
                <input type="number" value={karmaMins} onChange={(e) => setKarmaMins(Number(e.target.value) || 0)} className="w-full rounded border border-[#263444] bg-[#131E2B] px-2.5 py-1.5 font-mono-tech" />
              </label>
              <label className="space-y-1">
                <span className="text-[#9AA9BA]">Labor Rate ($/hr)</span>
                <input type="number" step="0.5" value={hourlyLaborUsd} onChange={(e) => setHourlyLaborUsd(Number(e.target.value) || 0)} className="w-full rounded border border-[#263444] bg-[#131E2B] px-2.5 py-1.5 font-mono-tech" />
              </label>
            </div>

            <div className="grid grid-cols-3 gap-3 rounded-xl border border-[#263444] bg-[#131E2B] p-3 text-center">
              <div>
                <p className="text-[11px] text-[#9AA9BA]">Est. Hours Saved</p>
                <p className="font-mono-tech text-lg font-bold text-[#32D6BE]">{hoursSaved.toLocaleString()}</p>
              </div>
              <div>
                <p className="text-[11px] text-[#9AA9BA]">Est. AI Operating Cost</p>
                <p className="font-mono-tech text-lg font-bold text-[#5B8CFF]">${aiOperatingCostUsd.toLocaleString()}</p>
              </div>
              <div>
                <p className="text-[11px] text-[#9AA9BA]">Productivity Value (Not Cash)</p>
                <p className="font-mono-tech text-lg font-bold text-emerald-400">${netProductivityDeltaUsd.toLocaleString()}</p>
              </div>
            </div>
            <p className="text-[11px] text-[#9AA9BA]">
              Note: Outputs reflect estimated time-reallocation productivity value under explicit assumptions—not guaranteed cash savings.
            </p>
          </div>
        </div>
      </section>

      <footer className="border-t border-[#263444] py-8 text-center text-xs text-[#9AA9BA]">
        <div className="mx-auto max-w-7xl px-4 flex flex-col sm:flex-row items-center justify-between gap-4">
          <p>KARMA AI — Knowledge-Assisted Reality and Multimodal Assessment · MIT License</p>
          <div className="flex items-center gap-4">
            <Link href="/field" className="hover:text-[#F1F5F9]">Field</Link>
            <Link href="/review" className="hover:text-[#F1F5F9]">Review</Link>
            <Link href="/labs" className="hover:text-[#F1F5F9]">Labs</Link>
            <a href="https://github.com/nirmalya-ghosh/KARMA-AI" target="_blank" rel="noreferrer" className="hover:text-[#F1F5F9]">
              GitHub Repository
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
