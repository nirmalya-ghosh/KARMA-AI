# KARMA AI — System Architecture

**KARMA AI (Knowledge-Assisted Reality and Multimodal Assessment)** is a protocol-driven, evidence-grounded frontline field intelligence platform built for EY Techathon 7.0 Challenge II.

## 1. Core Architectural Principle: Separating Probabilistic AI from Deterministic Logic

KARMA AI strictly isolates probabilistic LLM/ASR/VLM capabilities from deterministic state, validation, arithmetic, and authorization:

- **Probabilistic AI Layers May:** transcribe speech, detect language switches, propose candidate extracted fields with evidence pointers, summarize validated observations, and phrase clarification questions naturally.
- **Probabilistic AI Layers Must Never:** alter protocol rules, modify workflow states directly, perform final compliance arithmetic, fabricate missing observations, issue professional safety/engineering/medical/legal certifications, or bypass RBAC/RLS.

---

## 2. System Context Diagram

```mermaid
flowchart LR
    Worker["Frontline Worker (KARMA Field PWA / Mobile)"] -->|Voice, Photos, Docs| Gateway["KARMA API Gateway (FastAPI)"]
    Reviewer["Qualified Reviewer (KARMA Review)"] -->|Inspects Dossier & Evidence| Gateway
    Supervisor["Supervisor / Admin (KARMA Command & Studio)"] -->|Assigns Tasks & Manages Protocols| Gateway
    Engineer["Evaluation Engineer (KARMA Labs)"] -->|Runs Benchmarks & Ablations| Gateway

    Gateway --> Auth["Supabase Auth & PostgreSQL (RLS + Evidence Graph)"]
    Gateway --> Storage["Supabase Private Storage (Signed URLs)"]
    Gateway --> Speech["Speech Providers (Sarvam / Bhashini / Whisper / Adapter)"]
    Gateway --> Vision["Multimodal / OCR Providers (Gemini / PaddleOCR / OpenCV)"]
```

---

## 3. Container & 16-Layer Logical Architecture

```mermaid
flowchart TB
    subgraph Client["Experience Layers (1–3: Next.js App Router + PWA + IndexedDB)"]
        FieldUI["1. Worker Experience (KARMA Field)"]
        ReviewUI["2. Reviewer Experience (KARMA Review & Trace)"]
        AdminUI["3. Command, Studio & Labs (Admin & Eval)"]
    end

    subgraph API["API & Security Boundary (4, 15: FastAPI /api/v1 + SSE)"]
        Gateway["4. API Gateway, RBAC, Rate Limit, Schema Guard"]
        Audit["15. Security, Prompt-Injection Guard & Hash-Chained Audit"]
    end

    subgraph Intelligence["AI & Multimodal Pipelines (5–6, 8–9)"]
        SpeechLayer["5. Voice Processing & Voice Repair Engine"]
        EvidenceLayer["6. Multimodal Ingestion, Quality Gate, OCR & Extraction"]
        GroundingLayer["8. Protocol Retrieval & Grounding"]
        GraphLayer["9. Evidence Intelligence Graph"]
    end

    subgraph Deterministic["Deterministic Core (7, 10–13)"]
        WorkflowLayer["7. Persistent Workflow State Machine & Question Planner"]
        ValidationLayer["10. Safe Rule DSL & Decimal Calculation Engine"]
        UncertaintyLayer["11. Uncertainty & Clarification Engine"]
        AuthorityLayer["12. Authority Boundary & Escalation Engine"]
        ReportLayer["13. Task-Completion Quality Dossier & PDF/JSON/CSV Export"]
    end

    subgraph Persistence["Persistence & Telemetry (14, 16)"]
        DB["14. Supabase PostgreSQL (41 Tables + RLS) & Private Storage"]
        EvalLayer["16. Monitoring, Cost/Latency Telemetry & KARMA Labs"]
    end

    Client -->|HTTPS + JWT + SSE| API
    API --> Intelligence
    API --> Deterministic
    Intelligence -->|Validated Proposals Only| Deterministic
    Deterministic --> Persistence
    API --> Audit --> DB
```

---

## 4. Monorepo Structure

```text
KARMA-AI/
├── apps/
│   ├── web/                 # Next.js App Router (Public, Field, Review, Command, Trace, Studio, Labs)
│   └── mobile/              # Capacitor wrapper configuration (post-web stability)
├── services/                # Python FastAPI Modular Monolith
│   ├── api/                 # FastAPI entrypoint, /api/v1 routers, auth, SSE, audit middleware
│   ├── speech/              # Audio preprocessing, VAD, ASR provider adapters, Voice Repair, TTS
│   ├── evidence/            # File validation, hashing, quality gate, OCR, VLM extraction, graph links
│   ├── workflow/            # Deterministic state machine, adaptive question planner, authority guard
│   ├── validation/          # Safe rule DSL interpreter, decimal calc engine, contradiction detector
│   ├── reporting/           # Dossier builder, PDF/JSON/CSV exporter, manifest integrity
│   └── evaluation/          # Benchmark runner, baselines A/B/C, ablation & held-out metrics
├── packages/
│   ├── types/               # Shared TypeScript interfaces
│   ├── schemas/             # Shared JSON Schemas (protocol, extraction, dossier)
│   └── protocol-sdk/        # Protocol parsing and validation helpers
├── protocols/
│   ├── schemas/             # JSON Schema for protocol definitions
│   ├── synthetic-demo/      # Clearly labeled synthetic demonstration protocol
│   └── official/            # Placeholder for organizer-issued task pack
├── supabase/
│   ├── migrations/          # Versioned PostgreSQL DDL, indexes, RLS, storage buckets
│   └── seed/                # Permitted demo & evaluation seed data
├── datasets/                # Evaluation manifests, synthetic test cases, held-out manifests
├── tests/                   # unit, integration, e2e, security, accessibility, performance
└── docs/                    # Architecture, RTM, security, evaluation, competition docs
```

---

## 5. Deployment Architecture

```mermaid
flowchart LR
    GitHub["GitHub (nirmalya-ghosh/KARMA-AI) + GitHub Actions CI"] -->|Deploy Web| Vercel["Vercel (Next.js Frontend)"]
    GitHub -->|Build & Deploy Docker| BackendHost["Python Backend Host (Render / Container Runtime)"]
    Vercel -->|REST /api/v1 & SSE| BackendHost
    Vercel -->|Supabase Auth JWT| Supabase["Supabase (Postgres 17 + Auth + Private Storage)"]
    BackendHost -->|AsyncPG / Service Role| Supabase
```

---

## 6. Key Architecture Decisions (ADRs)

1. **Modular Monolith Backend (`services/*`):** Keeps speech, evidence, workflow, validation, reporting, and evaluation cleanly decoupled as Python packages inside one deployable FastAPI service, avoiding unnecessary microservice latency and operational overhead.
2. **PostgreSQL for Evidence Knowledge Graph:** Models nodes and typed relationships (`EXTRACTED_FROM`, `CONTRADICTS`, `VALIDATED_BY`, `SUPERSEDES`, `ESCALATED_TO`, etc.) in relational tables (`observation_evidence_links`, `contradiction_members`, `validation_results`, `audit_events`) with foreign-key integrity and RLS rather than adding a separate graph database.
3. **Protocol-Driven Execution:** Task checklists, field schemas, evidence requirements, deterministic validation rules, calculations, and authority boundaries live in versioned configuration (`protocol_versions`), pinned per `task_instances` row so official organizer task packs drop in without platform rebuilds.
4. **Offline-First Worker Queue:** `KARMA Field` caches active task protocols and queues audio/image/field mutations in IndexedDB (`Dexie.js`) with unique operation IDs and idempotency keys, clearly disclosing that cloud AI processing requires connectivity.
