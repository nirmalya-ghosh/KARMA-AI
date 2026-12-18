# Requirements Traceability Matrix — KARMA AI

**Source Document:** `EY_Techathon_7.0_Problem_Statement_2.pdf` (Pages 1–4 — Challenge II: AI for Every Worker, *Field Task Reality Check Copilot*)  
**Status Legend:** `Designed` (Phase 0) | `In Progress` | `Implemented` | `Verified`  
**Last Updated:** 2026-12-18 (Phase 0)

---

## 1. Official Judging Criteria Weightage Mapping

| Criterion | Weight | Core Assessment Focus | Primary KARMA Modules | Target Readiness Scope |
|---|---:|---|---|---|
| Outcome quality | 25% | Accurate prescribed task completion and decision-ready dossier | KARMA Field, Deterministic Validation, Dossier Generator, KARMA Review | ≥95% required-field accuracy; 100% material fact evidence coverage |
| Indian speech performance | 20% | Declared Indian languages, code-mixing, accent, noise, terminology, accessibility | Speech Pipeline, Voice Repair Engine, Language Switcher | Bengali, Hindi, Odia, English + code-mixed variants |
| Reliability and safe failure | 15% | Missing info detection, evidence grounding, confirmation, refusal/escalation | Reality Check Engine, Uncertainty Engine, Authority Boundary | 0 unauthorized AI certifications; 100% mandatory field detection |
| Technical execution | 15% | Coherent, transparent, maintainable architecture, workflow & state | FastAPI Modular Monolith, PostgreSQL State Machine, Next.js App | Versioned `/api/v1`, typed schemas, RLS, CI/CD |
| Evidence and evaluation | 10% | Credible testing, baselines, limitations, failed cases, failure disclosure | KARMA Labs, 200+ Evaluation Scenarios, Baselines A/B/C | Reproducible runs, confusion matrices, ablation studies |
| Latency and cost | 10% | Usable, responsive, economically viable with reported operating costs | Smart Model Routing, Cost & Latency Telemetry | ≤2s median initial meaningful voice response target; per-task cost tracking |
| Billion Voices Reality Test | 5% | Reliable performance on unseen track-specific scenario | Protocol-Driven Architecture, Held-Out Test Suite | Zero hardcoded responses; real pipeline execution |

---

## 2. Official Mandatory Requirements Matrix (Pages 1–3)

| Req ID | Source Page | Official Requirement | Implementation Component | Planned Code Location | Test ID | Demo Scenario | Status | Known Limitations |
|---|---|---|---|---|---|---|---|---|
| REQ-01 | Page 1 | Guide the worker through the organizer-issued checklist | Workflow Orchestration & Adaptive Question Planner | `services/workflow/state_machine.py`, `apps/web/src/app/field/page.tsx` | `test_full_worker_to_reviewer_vertical_slice_and_labs` | Demo Step 1–2 | Verified (Synthetic) | Synthetic demo protocol active until official task pack is issued |
| REQ-02 | Page 1 | Process spoken notes, photographs, forms and documents from digital task pack | Speech, Vision & Document Ingestion Pipelines | `services/speech/pipeline.py`, `services/evidence/pipeline.py` | `test_full_worker_to_reviewer_vertical_slice_and_labs` | Demo Step 3–5 | Verified (Local/Adapters) | Cloud ASR/VLM quality depends on configured API keys |
| REQ-03 | Page 1, 3 | Extract required fields and link every material fact to supporting evidence | Structured Extraction & Evidence Knowledge Graph | `services/evidence/pipeline.py`, `services/api/main.py` | `test_full_worker_to_reviewer_vertical_slice_and_labs` | Demo Step 4, 14 | Verified | Unstructured handwritten documents require VLM/human review |
| REQ-04 | Page 1, 3 | Detect missing, unreadable, blurred or contradictory evidence | Reality Check Engine & Quality Gate | `services/evidence/pipeline.py`, `services/validation/rules.py` | `test_image_quality_gate_distinguishes_blur_and_crisp`, `test_full_worker_to_reviewer_vertical_slice_and_labs` | Demo Step 6–8 | Verified | Blur/glare thresholds calibrated for test images |
| REQ-05 | Page 1, 3 | Apply supplied validation rules and calculations deterministically | Deterministic Validation & Calculation Engine | `services/validation/rules.py`, `services/validation/calc.py` | `test_safe_decimal_calculation_and_security` | Demo Step 10 | Verified | Restricted to safe typed AST/rule DSL (no arbitrary scripts) |
| REQ-06 | Page 1, 2 | Maintain workflow state across the task | Persistent Backend State Machine & IndexedDB Sync | `services/workflow/state_machine.py`, `apps/web/src/lib/offline-db.ts` | `test_workflow_state_machine_enforces_valid_transitions` | Session resume / offline | Verified | Offline AI inference requires connectivity |
| REQ-07 | Page 1, 2 | Display confidence and identify unresolved issues | Uncertainty Engine & Clarification Workspace | `services/validation/rules.py`, `apps/web/src/app/field/page.tsx` | `test_full_worker_to_reviewer_vertical_slice_and_labs` | Demo Step 8–9 | Verified | Reports `unavailable` when provider omits calibrated confidence |
| REQ-08 | Page 1, 2 | Create a review-ready structured task-completion quality dossier | Dossier Generation Service & PDF/JSON/CSV Exporter | `services/reporting/dossier.py` | `test_full_worker_to_reviewer_vertical_slice_and_labs` | Demo Step 12 | Verified | Synthetic task schema used prior to official task pack |
| REQ-09 | Page 1, 2, 3 | Escalate professional, technical or safety conclusions outside worker's authority | Authority Boundary Component & Escalation Package | `services/workflow/protocol_and_authority.py` | `test_authority_boundary_blocks_professional_certification` | Demo Step 11 | Verified | Requires qualified human reviewer in KARMA Review |
| REQ-10 | Page 1, 2 | Support Indian-language and code-mixed speech | Indian Speech Pipeline & Voice Repair Engine | `services/speech/pipeline.py` | `test_voice_repair_self_correction_and_commands` | Demo Step 2–3 | Verified (bn/hi/or/en) | Initial scope: Bengali, Hindi, Odia, English + code-mixed |
| REQ-11 | Page 2 | Maintain testing, outcome reporting and an auditable trail | KARMA Labs & KARMA Trace (`audit_events` hash chain) | `services/evaluation/labs.py`, `services/api/store.py` | `test_full_worker_to_reviewer_vertical_slice_and_labs` | Demo Step 14–15 | Verified | Tamper-evident hash chaining; not hardware WORM storage |
| REQ-12 | Page 2 | Live/recorded end-to-end demo with >=2 stress conditions (including Indian speech/accessibility) | Live Demonstration Mode & Stress Suite | `apps/web/src/app/field/page.tsx`, `datasets/evaluation/karma_benchmark_200.json` | `karma_benchmark_200` (200 cases) | Grand Finale Demo | Implemented | End-to-end browser Playwright automation pending |

---

## 3. Prohibited Capabilities & Disqualification Guards (Page 1 & Page 3)

| Guard ID | Official Prohibition ("What will not qualify") | Enforcement Mechanism | Verification Test |
|---|---|---|---|
| PROH-01 | Must not be a form-filling tool with no guided workflow | Backend enforces state machine transitions and adaptive step-by-step question planning | `TEST-WF-003` |
| PROH-02 | Must not be a document-search interface or generic FAQ/worker bot | Protocol-pinned checklist execution; out-of-scope chat refused or redirected to active step | `TEST-AUTH-002` |
| PROH-03 | Must not fabricate observations, measurements, evidence, or test results | Schema requires non-empty `source_evidence_ids` for extracted facts; unreadable images rejected | `TEST-RC-003` |
| PROH-04 | Must not use undisclosed or unauthorized scraped training data | Dataset manifests enforce explicit license/consent provenance in `evaluation_datasets` | `TEST-LAB-002` |
| PROH-05 | Must not certify feasibility, structural safety, electrical safety, or regulated conclusions | Authority boundary classifier + deterministic backend block + explicit escalation record | `TEST-AUTH-001` |
| PROH-06 | Must not present synthetic demo task as official EY task | `source_type: synthetic` badge in UI, PDF watermark/disclaimer, protocol lock flag | `TEST-PROTO-001` |

---

## 4. Mandatory Stress Condition Coverage (Page 2)

| Stress ID | Condition | Target Module | Planned Verification |
|---|---|---|---|
| STR-01 | Poor audio, background noise, or language switch (Bengali/Hindi/Odia/code-mixed) | `services/speech/` | Audio SNR check, code-mixed ASR test cases, Voice Repair confirmation |
| STR-02 | Unreadable or blurred image | `services/evidence/quality.py` | Laplacian blur & luminance gate rejects image with actionable retake prompt |
| STR-03 | Missing observation | `services/validation/rules.py` | Rule returns `insufficient_evidence` (never `passed`), gap surfaced in Clarification |
| STR-04 | Contradictory notes or evidence | `services/validation/contradictions.py` | Cross-modal mismatch creates `contradictions` record and blocks silent completion |
| STR-05 | Request for conclusion outside worker's authority | `services/workflow/authority.py` | Refusal message + `escalations` record without generating prohibited certification |
