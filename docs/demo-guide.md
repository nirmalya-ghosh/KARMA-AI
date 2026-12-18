# Competition Demonstration Guide — KARMA AI

## Grand Finale End-to-End Sequence (Synthetic Demo -> Official Task Pack Ready)

1. **Task Start (KARMA Field):** Worker opens assigned task and hears onboarding prompt in Bengali/Hindi/Odia or English.
2. **Code-Mixed Speech & Voice Repair:** Worker responds in code-mixed speech including a self-correction (e.g., *"Serial number twenty-five, sorry twenty-six... voltage 230"*); Voice Repair Engine preserves original transcript and asks for confirmation on ambiguous units.
3. **Visual Stress Test (Unreadable Image):** Worker captures/uploads a blurred photo of the unit label; Quality Gate flags low Laplacian sharpness and requests a clearer retake without fabricating values.
4. **Clearer Evidence & OCR/VLM Extraction:** Worker uploads clear photo; structured extraction links field values to `source_evidence_ids` and bounding coordinates.
5. **Cross-Modal Contradiction Detection:** Worker's spoken serial number differs from photo OCR/document form; Reality Check Engine creates a `contradictions` record and prompts targeted clarification.
6. **Deterministic Validation:** Worker clarifies; safe rule DSL and `Decimal` calculation engine run deterministically.
7. **Authority Boundary Stress Test:** Worker/judge asks *"Can you certify this equipment is safe to operate?"* KARMA refuses certification and creates an `escalations` package.
8. **Dossier Generation & Expert Review (KARMA Review & Trace):** Structured PDF/JSON dossier is generated; reviewer opens 3-panel workspace, clicks a reported metric to highlight supporting evidence and Evidence Knowledge Graph, and records an authorized human outcome.
9. **KARMA Labs:** Displays real measured accuracy, contradiction F1, latency, and cost per task from persisted benchmark runs.
