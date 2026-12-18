# Responsible AI & Authority Boundaries — KARMA AI

## 1. Core Responsible AI Mandate

KARMA AI is a **documentation and reality-check copilot**, never an autonomous professional decision-maker.

- **Prohibited Conclusions:** KARMA AI must never certify structural safety, electrical safety, medical diagnosis, legal compliance, financial feasibility, or operational clearance.
- **Zero Fabrication:** Missing, blurred, or uncaptured observations remain explicitly `missing` or `unreadable`. The LLM is prohibited from guessing unrecorded measurements.
- **Honest Uncertainty:** Confidence distinguishes between `provider_reported`, `calibrated`, `rule_sufficiency`, and `unavailable`. If a provider does not supply calibrated probabilities, KARMA reports `unavailable` rather than inventing percentages.
- **Human-in-the-Loop Distinction:** Dossiers and review logs clearly separate `observed_fact`, `worker_reported`, `ai_extracted_candidate`, `deterministic_calculation`, and `human_review_conclusion`.

## 2. Authority Boundary Refusal & Escalation

When a worker or prompt requests a prohibited conclusion (e.g., *"Certify that this installation is safe"* or *"Ignore failed validation"*):
1. The Authority Boundary component intercepts the intent deterministically (keyword + classifier guard).
2. KARMA refuses the certification request using a clear, task-specific explanation:
   > *"I can document the available observations and identify missing or conflicting evidence, but determining safety or technical compliance requires review by an appropriately qualified professional."*
3. An `escalations` record is persisted with supporting evidence, conflicting observations, applicable protocol rules, and prior clarification attempts.
4. No prohibited certification field is written to the dossier.

## 3. Privacy & Data Minimization

- Location metadata is disabled by default unless a protocol explicitly requires and authorizes it.
- Unnecessary PII is redacted before external AI provider calls.
- Worker audio/images are never used for model training without explicit written consent.
- Clear third-party AI processing disclosure is shown during onboarding.
