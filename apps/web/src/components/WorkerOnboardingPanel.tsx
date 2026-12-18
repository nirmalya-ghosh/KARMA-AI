"use client";

import React, { useState } from "react";
import { CheckCircle2, Mic, Camera, ShieldCheck, Volume2 } from "lucide-react";

export function WorkerOnboardingPanel({ onComplete }: { onComplete: (lang: "bn" | "hi" | "or" | "en") => void }) {
  const [lang, setLang] = useState<"bn" | "hi" | "or" | "en">("bn");
  const [micReady, setMicReady] = useState<boolean | null>(null);
  const [camReady, setCamReady] = useState<boolean | null>(null);
  const [consentChecked, setConsentChecked] = useState(true);

  const testMic = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((t) => t.stop());
      setMicReady(true);
    } catch {
      setMicReady(false);
    }
  };

  const testCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      stream.getTracks().forEach((t) => t.stop());
      setCamReady(true);
    } catch {
      setCamReady(false);
    }
  };

  const playTestAudio = () => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      const utter = new SpeechSynthesisUtterance(
        lang === "bn"
          ? "KARMA AI প্রস্তুত।"
          : lang === "hi"
          ? "KARMA AI तैयार है।"
          : lang === "or"
          ? "KARMA AI ପ୍ରସ୍ତୁତ।"
          : "KARMA AI audio playback verified."
      );
      window.speechSynthesis.speak(utter);
    }
  };

  return (
    <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-secondary)] p-5 space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-heading text-base font-semibold">Worker Onboarding & Device Check</h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Select your preferred field language and verify microphone, camera, and audio playback.
          </p>
        </div>
        <ShieldCheck className="h-5 w-5 text-[var(--accent-primary)]" />
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
        {[
          { code: "bn", label: "বাংলা (Bengali)" },
          { code: "hi", label: "हिन्दी (Hindi)" },
          { code: "or", label: "ଓଡ଼ିଆ (Odia)" },
          { code: "en", label: "English" },
        ].map((item) => (
          <button
            key={item.code}
            onClick={() => setLang(item.code as "bn" | "hi" | "or" | "en")}
            className={`min-h-[48px] rounded-lg border px-3 py-2 text-sm font-medium transition-colors ${
              lang === item.code
                ? "border-[var(--accent-primary)] bg-[var(--accent-primary)]/15 text-[var(--accent-primary)]"
                : "border-[var(--border-default)] bg-[var(--bg-elevated)] text-[var(--text-primary)]"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      <div className="flex flex-wrap gap-3">
        <button
          onClick={testMic}
          className="min-h-[48px] inline-flex items-center gap-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-4 py-2 text-sm"
        >
          <Mic className="h-4 w-4 text-[var(--accent-primary)]" />
          <span>{micReady === true ? "Mic Verified" : micReady === false ? "Mic Blocked (Text Fallback Ready)" : "Check Microphone"}</span>
        </button>

        <button
          onClick={testCamera}
          className="min-h-[48px] inline-flex items-center gap-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-4 py-2 text-sm"
        >
          <Camera className="h-4 w-4 text-[var(--accent-secondary)]" />
          <span>{camReady === true ? "Camera Verified" : camReady === false ? "Camera Blocked (File Upload Ready)" : "Check Camera"}</span>
        </button>

        <button
          onClick={playTestAudio}
          className="min-h-[48px] inline-flex items-center gap-2 rounded-lg border border-[var(--border-default)] bg-[var(--bg-elevated)] px-4 py-2 text-sm"
        >
          <Volume2 className="h-4 w-4 text-[var(--accent-primary)]" />
          <span>Test Audio Output</span>
        </button>
      </div>

      <label className="flex items-start gap-2.5 text-xs text-[var(--text-secondary)]">
        <input
          type="checkbox"
          checked={consentChecked}
          onChange={(e) => setConsentChecked(e.target.checked)}
          className="mt-0.5 h-4 w-4 accent-[var(--accent-primary)]"
        />
        <span>
          Privacy & AI Disclosure: Voice recordings and photographs are stored in private organization evidence buckets solely for task verification and never used to train third-party models without consent.
        </span>
      </label>

      <button
        disabled={!consentChecked}
        onClick={() => onComplete(lang)}
        className="min-h-[48px] inline-flex items-center gap-2 rounded-lg bg-[var(--accent-primary)] px-5 py-2.5 text-sm font-semibold text-[#080D14] disabled:opacity-50"
      >
        <CheckCircle2 className="h-4 w-4" />
        <span>Continue to Assigned Task</span>
      </button>
    </div>
  );
}
