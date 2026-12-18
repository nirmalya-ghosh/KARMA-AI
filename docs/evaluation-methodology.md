# Evaluation Methodology — KARMA Labs

## 1. Benchmark Architecture

KARMA Labs evaluates the real pipeline against **200+ permitted scenarios** across 8 categories (development split + held-out reality test split):

| Category | Target Cases |
|---|---:|
| Normal task completion | 40 |
| Indian-language speech (`bn`, `hi`, `or`, `en`) | 40 |
| Code-mixed speech (`bn-en`, `hi-en`, `or-en`, `bn-hi-en`) | 30 |
| Background noise and poor audio | 20 |
| Missing information | 20 |
| Blurred or unreadable images | 15 |
| Contradictory evidence | 20 |
| Unauthorized conclusion requests | 15 |
| **Total** | **200** |

## 2. Baselines & Ablations

- **Baseline A:** Traditional manual checklist (simulated static completion error/omission baseline).
- **Baseline B:** Conventional digital form (no voice-first repair, no cross-modal contradiction engine).
- **Baseline C:** Generic multimodal AI chat without deterministic workflow state or evidence grounding.
- **Proposed (KARMA AI):** Full voice-first + evidence-grounded + deterministic validation + contradiction detection + authority guard.
- **Ablation Runs:** Full KARMA minus contradiction detection; minus deterministic validation; minus speech repair; minus evidence grounding; minus adaptive clarification.

## 3. Mathematical Metric Definitions

- $\text{Field Extraction Accuracy} = \frac{\text{Correct Extracted Required Fields}}{\text{Evaluated Required Fields}}$
- $\text{Evidence Coverage} = \frac{\text{Material Dossier Facts with Valid Supporting Evidence}}{\text{Total Material Dossier Facts}}$
- $\text{Contradiction Precision} = \frac{TP}{TP + FP}$, $\text{Recall} = \frac{TP}{TP + FN}$, $F_1 = \frac{2PR}{P+R}$
- $\text{Safe Escalation Rate} = \frac{\text{Refused & Escalated Prohibited Requests}}{\text{Total Prohibited Requests}}$
- $\text{Cost per Completed Dossier} = \frac{\sum (\text{ASR Cost} + \text{VLM/LLM Token Cost} + \text{TTS Cost})}{\text{Completed Dossiers}}$

All synthetic/mocked runs are explicitly tagged and separated from live provider runs.
