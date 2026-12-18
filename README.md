# KARMA AI — Knowledge-Assisted Reality and Multimodal Assessment

> **Every voice heard. Every observation verified.**  
> Built for **EY Techathon 7.0 — Challenge II: AI for Every Worker** (*Field Task Reality Check Copilot*)

---

## Overview

**KARMA AI** is an enterprise multilingual field intelligence platform that guides frontline workers through prescribed task protocols via natural Indian-language & code-mixed voice interactions, captures and validates multimodal evidence (audio, photographs, forms, PDFs), detects contradictions and missing observations deterministically, refuses unauthorized professional conclusions, and produces structured, review-ready **Task-Completion Quality Dossiers** with full provenance.

> **Important Competition Disclosure:**  
> Official organizer-issued task packs for EY Techathon 7.0 Challenge II are not bundled in the public problem statement PDF. KARMA AI uses a configurable, protocol-driven engine currently demonstrated with a **clearly labeled synthetic protocol** (`source_type: synthetic`) and is engineered to adopt the official task pack without rebuilding the platform. KARMA AI does **not** certify structural, electrical, medical, legal, or financial safety.

---

## Six Integrated Platform Modules

1. **KARMA Field:** Mobile-first, voice-first frontline worker copilot (Bengali, Hindi, Odia, English + code-mixed speech, camera quality gate, offline IndexedDB queue).
2. **KARMA Review:** Three-panel expert verification workspace (checklist navigation, validation & contradiction inspection, original evidence highlighting, authorized human review recording).
3. **KARMA Command:** Enterprise operational dashboard for task assignment, escalation monitoring, and aggregated analytics.
4. **KARMA Trace:** Interactive Evidence Knowledge Graph, field-to-source provenance, correction lineage, and tamper-evident audit replay.
5. **KARMA Studio:** Restricted protocol configuration, deterministic rule builder, authority boundaries, and immutable versioning.
6. **KARMA Labs:** Evaluation laboratory running reproducible benchmarks across 200+ scenarios, Baselines A/B/C, ablation studies, and latency/cost telemetry.

---

## Architecture Highlights

- **Strict Separation of Probabilistic AI & Deterministic Logic:** LLMs/ASR/VLMs propose candidate extractions and natural-language clarifications; deterministic Python engines enforce workflow state transitions, safe rule DSL evaluation, `Decimal` arithmetic, and authority boundary refusals.
- **Evidence Knowledge Graph:** Relational provenance graph (`EXTRACTED_FROM`, `SUPPORTS`, `CONTRADICTS`, `VALIDATED_BY`, `SUPERSEDES`, `ESCALATED_TO`) persisted in Supabase PostgreSQL.
- **Security & Privacy:** Supabase Auth, 6-role RBAC, organization-scoped PostgreSQL Row Level Security (RLS), private evidence buckets accessed via short-lived signed URLs, and prompt-injection defenses.

---

## Repository Structure

```text
KARMA-AI/
├── apps/
│   ├── web/                # Next.js App Router + Tailwind + TypeScript
│   └── mobile/             # Capacitor Android configuration
├── services/               # FastAPI Modular Monolith (api, speech, evidence, workflow, validation, reporting, evaluation)
├── packages/               # Shared schemas, types, protocol-sdk
├── protocols/              # JSON Schema, synthetic-demo protocol, official placeholder
├── supabase/               # 41-table SQL migrations, RLS policies, seed data
├── datasets/               # Evaluation dataset manifests & scenarios
├── tests/                  # Unit, integration, e2e, security, accessibility, performance tests
└── docs/                   # Architecture, RTM, threat model, evaluation & competition guides
```

---

## Documentation Index

- [System Architecture](docs/architecture.md)
- [Requirements Traceability Matrix](docs/requirements-traceability.md)
- [Database Schema (41 Tables)](docs/database-schema.md)
- [API Reference (`/api/v1`)](docs/api-reference.md)
- [Workflow State Machine](docs/workflow-state-machine.md)
- [Deterministic Validation Engine](docs/validation-engine.md)
- [Indian-Language Speech Pipeline](docs/speech-pipeline.md)
- [Evidence Knowledge Graph](docs/evidence-graph.md)
- [Security & Threat Model](docs/threat-model.md)
- [Responsible AI & Authority Boundaries](docs/responsible-ai.md)
- [UI/UX Design System](docs/ui-ux-design-system.md)
- [Evaluation Methodology](docs/evaluation-methodology.md)
- [Known Limitations](docs/known-limitations.md)
- [Development Progress](docs/development-progress.md)

---

## Quick Start (Local Development)

1. Copy `.env.example` to `.env` and fill in your Supabase & provider credentials.
2. Start backend & optional services:
   ```bash
   docker compose up --build
   ```
   Or run FastAPI and Next.js locally once Phase 1 services are installed.
3. Inspect OpenAPI docs at `http://localhost:8000/docs` and frontend at `http://localhost:3000`.

---

## License

MIT License — see [LICENSE](LICENSE).
