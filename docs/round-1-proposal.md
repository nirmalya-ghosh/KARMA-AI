# KARMA AI — EY Techathon 7.0 Round 1 Proposal & Technical Q&A

## 1. Round 1 Proposal Outline (Section 153 Alignment)

1. **Problem Understanding:** Frontline workers face checklist-heavy verification tasks in noisy environments using Indian and code-mixed speech, incomplete photos, and paper/PDF logs while lacking real-time validation.
2. **Real-World Worker Challenges:** Typing on small mobile screens outdoors, regional accents and code-mixing (`bn-en`, `hi-en`, `or-en`), blurry labels, silent transcription errors on serial numbers, and intermittent connectivity.
3. **Existing Workflow Limitations:** Paper checklists miss fields (`0%` missing-field detection in Baseline A), digital forms fail to catch cross-modal contradictions (`0.00` F1 in Baseline B), and generic LLM chat bots fabricate observations or issue unsafe conclusions (`15` unauthorized conclusions in Baseline C).
4. **KARMA AI Solution:** Voice-first, protocol-driven Field Task Reality Check Copilot separating probabilistic AI proposals from deterministic Python validation, contradiction detection, and authority boundaries.
5. **Voice-First UX:** Large central microphone button, Bengali/Hindi/Odia/English + code-mixed support, Voice Repair self-correction (`"2481, sorry 2487"`), unit confirmation prompts, and full text/caption fallback.
6. **Evidence Intelligence & Reality Check Engine:** Laplacian blur/brightness/glare Quality Gate, perceptual dHash duplicate detection, PDF/OCR extraction, and cross-modal contradiction creation.
7. **Deterministic Validation:** Safe AST-restricted `Decimal` arithmetic (`services/validation/calc.py`) and typed rule DSL (`services/validation/rules.py`) that never mark missing inputs as `passed`.
8. **System Architecture:** Next.js App Router (`apps/web`) + FastAPI Modular Monolith (`services/`) + 41-table Supabase PostgreSQL schema with RLS and private signed-URL storage.
9. **Responsible AI:** Hard prohibition on professional safety, medical, engineering, legal, or financial certifications; explicit `escalations` packages for qualified human reviewers.
10. **Evaluation Methodology:** 200-scenario dataset (`datasets/evaluation/karma_benchmark_200.json`) across 8 categories, comparing `karma_full` against Baselines A/B/C and 4 component ablations.

---

## 2. Technical Q&A Reference (Section 157)

- **Why is this more than a generic multimodal chatbot?**  
  Workflow transitions are enforced by a 14-state backend state machine (`services/workflow/state_machine.py`), checklists and rules are pinned to versioned protocols (`protocols/`), and the primary deliverable is a 24-section signed Task-Completion Quality Dossier (`services/reporting/dossier.py`), not a chat log.
- **How does KARMA prevent fabricated observations?**  
  Every extracted observation must link to non-empty persisted `source_evidence_ids`, blurry/dark images are rejected at the Quality Gate before extraction, and unavailable confidence is explicitly labeled `unavailable`.
- **How are contradictions detected?**  
  `detect_contradictions` in `services/validation/rules.py` compares normalized values and converted units across modalities (voice vs photo OCR vs document) and applies exact matching for identifiers (`exact_match_required: true`).
- **What prevents unauthorized professional conclusions?**  
  `check_authority_boundary` in `services/workflow/protocol_and_authority.py` intercepts certification/bypass requests deterministically, returns a clear refusal, and persists an `escalations` record for `KARMA Review`.
- **What are the current limitations?**  
  See [known-limitations.md](./known-limitations.md): synthetic demo protocol active until official task pack release; live cloud ASR/VLM accuracy and network latency require configured external API keys.
