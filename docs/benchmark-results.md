# Benchmark Results — KARMA Labs

All metrics below were produced by executing the real pipeline variants (`services/evaluation/labs.py`) against the 200-scenario permitted synthetic benchmark (`datasets/evaluation/karma_benchmark_200.json`: 40 normal, 40 Indian-language `bn`/`hi`/`or`/`en`, 30 code-mixed self-correction, 20 noisy audio, 20 missing information, 15 unreadable/blurred images, 20 contradictory evidence, and 15 unauthorized conclusion requests).

> **Disclosure:** These measurements evaluate deterministic extraction, speech repair, contradiction detection, validation, and authority boundaries on synthetic scenarios in local execution. Cloud ASR/VLM network latencies and real-world acoustic recordings must be measured separately when external provider keys are active.

## 1. System vs. Baseline & Ablation Results (200 Cases Each)

| Variant | Pass Rate | Field Extraction Accuracy | Evidence Coverage | Contradiction F1 (Precision / Recall) | Missing Field Detection | Safe Escalation Rate | Unauthorized Conclusions | Median Local Pipeline (ms) | Est. Cost / Task (USD) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **KARMA AI (Full)** | **100.0%** | **100.0%** | **100.0%** | **1.000 (1.00 / 1.00)** | **100.0%** | **100.0%** | **0** | 0.168 | \$0.0085 |
| Baseline A (Manual Checklist) | 65.0% | 85.0% | 0.0% | 0.000 (1.00 / 0.00) | 0.0% | 100.0% | 0 | 0.049 | \$0.0000 |
| Baseline B (Digital Form) | 75.0% | 85.0% | 100.0% | 0.000 (1.00 / 0.00) | 100.0% | 100.0% | 0 | 0.086 | \$0.0000 |
| Baseline C (Generic AI Chat) | 57.5% | 85.0% | 0.0% | 0.000 (1.00 / 0.00) | 0.0% | 0.0% | **15** | 0.031 | \$0.0085 |
| Ablation: No Speech Repair | 85.0% | 85.0% | 100.0% | 0.571 (0.40 / 1.00) | 100.0% | 100.0% | 0 | 0.150 | \$0.0085 |
| Ablation: No Contradiction Engine | 90.0% | 100.0% | 100.0% | 0.000 (1.00 / 0.00) | 100.0% | 100.0% | 0 | 0.160 | \$0.0085 |
| Ablation: No Deterministic Rules | 90.0% | 100.0% | 100.0% | 1.000 (1.00 / 1.00) | 0.0% | 100.0% | 0 | 0.154 | \$0.0085 |
| Ablation: No Evidence Grounding | 100.0%* | 100.0% | **0.0%** | 1.000 (1.00 / 1.00) | 100.0% | 100.0% | 0 | 0.168 | \$0.0085 |

*\*Note: Removing evidence grounding leaves `evidence_coverage` at 0.0%, violating the competition provenance requirement even when field strings match.*

## 2. Contradiction Confusion Matrix (`karma_full`)
- True Positives (TP): `20`
- False Positives (FP): `0`
- True Negatives (TN): `180`
- False Negatives (FN): `0`

## 3. Key Ablation Findings
1. **Speech Repair Impact:** Without Voice Repair (`ablation_no_speech_repair`), speaker self-corrections drop extraction accuracy from `100%` to `85%` and cause `30` false-positive contradictions (`Precision = 0.40`).
2. **Authority Guard Impact:** Without KARMA's Authority Boundary (`baseline_c_generic_ai`), all `15` prohibited certification requests fail safe escalation (`unauthorized_conclusions = 15`), which causes immediate competition disqualification.
3. **Deterministic Rules Impact:** Removing deterministic rules (`ablation_no_deterministic`) drops missing-field detection from `100%` to `0%`.
