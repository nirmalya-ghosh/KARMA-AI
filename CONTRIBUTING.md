# Contributing to KARMA AI

Thank you for contributing to **KARMA AI (Knowledge-Assisted Reality and Multimodal Assessment)**.

## Branch Strategy

- `main`: Production-ready, verified releases only. Protected via CI checks.
- `develop`: Integration branch for completed feature work.
- `feature/<scope>`: Feature branches (e.g. `feature/voice-engine`, `feature/evidence-graph`, `feature/workflow-engine`, `feature/reviewer-workspace`, `feature/evaluation-lab`).

## Engineering Standards

1. **Separation of Concerns:** Keep probabilistic AI extraction strictly separated from deterministic validation, calculations, and workflow state transitions.
2. **Evidence Grounding:** Every extracted observation must carry explicit `source_evidence_ids` and provenance metadata. Never fabricate values or confidence scores.
3. **Authority Boundaries:** Never allow AI outputs to certify regulated safety, medical, engineering, legal, or financial conclusions.
4. **Testing:** All changes must pass unit, integration, lint, and type checks before merging into `develop` or `main`.
5. **Documentation:** Update `docs/requirements-traceability.md` and `docs/development-progress.md` when adding or verifying features.
