# Indian-Language Speech Intelligence Pipeline — KARMA AI

## 1. End-to-End Pipeline

```mermaid
flowchart LR
    Mic["Microphone / Audio Upload"] --> Pre["Audio Preprocessing (Normalize, VAD, SNR, Clipping)"]
    Pre --> Gate{"Audio Quality OK?"}
    Gate -->|Clipped / Too Noisy| Retry["Actionable Retake Prompt"]
    Gate -->|OK| ASR["Provider Adapter (Sarvam / Bhashini / Whisper / Mock)"]
    ASR --> Lang["Segment Language & Code-Mix Tagging (bn, hi, or, en)"]
    Lang --> Repair["Voice Repair Engine (Self-Correction, Unit Ambiguity, Number Norm)"]
    Repair --> Intent["Allowlisted Command & Field Extraction"]
    Intent --> Planner["Workflow & Adaptive Question Planner"]
    Planner --> TTS["Concise TTS Response + Text Fallback"]
```

## 2. Language Scope & Honest Claims

- **Initial Supported Languages:** Bengali (`bn`), Hindi (`hi`), Odia (`or`), English (`en`), plus code-mixed combinations (`bn-en`, `hi-en`, `or-en`, `bn-hi-en`).
- Languages not yet evaluated in `KARMA Labs` are never claimed as verified.
- Native script and romanized/transliterated transcripts are preserved side-by-side when helpful so domain identifiers (serial numbers, alphanumeric codes) are never mangled by translation.

## 3. Voice Repair Engine

1. **Self-Correction Detection:** Detects patterns like *"twenty-five, sorry, twenty-six"* or *"panchish, na chhabbish"* (`bn`) / *"pachis, nahi chhabis"* (`hi`), preserves the original raw transcript, marks the superseded utterance, and proposes the repaired candidate value.
2. **Unit Ambiguity Guard:** If a numeric measurement lacks an explicit unit where the protocol defines multiple allowed units (`mm` vs `cm`, `V` vs `mV`), KARMA refuses to guess silently and emits a targeted confirmation prompt.
3. **Identifier Normalization:** Preserves exact alphanumeric casing/digits without fuzzy autocorrection.
