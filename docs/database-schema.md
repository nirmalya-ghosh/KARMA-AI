# Database Schema — KARMA AI

KARMA AI uses **Supabase PostgreSQL 17** with UUID primary keys, foreign-key constraints, organization-scoped Row Level Security (RLS), JSONB for protocol/dossier payloads, and private Supabase Storage buckets.

## 1. Entity Relationship Overview

```mermaid
erDiagram
    organizations ||--o{ memberships : has
    profiles ||--o{ memberships : belongs_to
    organizations ||--o{ teams : owns
    organizations ||--o{ protocols : defines
    protocols ||--o{ protocol_versions : versions
    protocol_versions ||--o{ checklist_steps : contains
    checklist_steps ||--o{ field_definitions : requires
    checklist_steps ||--o{ evidence_requirements : expects
    protocol_versions ||--o{ validation_rules : enforces
    protocol_versions ||--o{ task_instances : pins
    task_instances ||--o{ task_assignments : assigns
    task_instances ||--o{ task_step_states : tracks
    task_instances ||--o{ conversations : hosts
    conversations ||--o{ conversation_messages : logs
    conversation_messages ||--o{ audio_segments : links
    task_instances ||--o{ evidence_items : stores
    evidence_items ||--o{ evidence_processing_jobs : processes
    task_instances ||--o{ extracted_observations : records
    extracted_observations ||--o{ observation_evidence_links : grounded_in
    evidence_items ||--o{ observation_evidence_links : supports
    task_instances ||--o{ validation_runs : executes
    validation_runs ||--o{ validation_results : produces
    task_instances ||--o{ contradictions : detects
    contradictions ||--o{ contradiction_members : involves
    task_instances ||--o{ clarification_requests : opens
    clarification_requests ||--o{ clarification_responses : answers
    task_instances ||--o{ escalations : triggers
    task_instances ||--o{ dossiers : generates
    dossiers ||--o{ dossier_versions : snapshots
    dossiers ||--o{ reviews : undergoes
    reviews ||--o{ review_comments : receives
```

## 2. Complete 41-Table Inventory

| # | Table | Category | Primary Purpose |
|---|---|---|---|
| 1 | `organizations` | Identity & Tenancy | Tenant boundaries, settings, retention policy |
| 2 | `profiles` | Identity & Tenancy | User display name, preferred language, accessibility settings |
| 3 | `memberships` | Identity & Tenancy | User-to-org RBAC role (`worker`, `reviewer`, `supervisor`, `org_admin`, `eval_engineer`, `platform_admin`) |
| 4 | `teams` | Identity & Tenancy | Operational worker and reviewer groups |
| 5 | `protocols` | Protocol Engine | Protocol identity and source classification (`official` vs `synthetic`) |
| 6 | `protocol_versions` | Protocol Engine | Immutable versioned protocol specification (`draft`, `validated`, `published`, `deprecated`, `archived`) |
| 7 | `checklist_steps` | Protocol Engine | Ordered checklist requirements per protocol version |
| 8 | `field_definitions` | Protocol Engine | Typed field schemas, allowed units, confirmation flags |
| 9 | `evidence_requirements` | Protocol Engine | Required media types, quality gates, minimum counts |
| 10 | `validation_rules` | Protocol Engine | Versioned deterministic rule & calculation definitions |
| 11 | `task_instances` | Workflow Execution | Assigned task pinned to an immutable `protocol_version_id` |
| 12 | `task_assignments` | Workflow Execution | Assigned worker/reviewer mappings and deadlines |
| 13 | `task_step_states` | Workflow Execution | Step-level completion, clarification, and blocking state |
| 14 | `conversations` | Voice & Context | Guided task conversation sessions |
| 15 | `conversation_messages` | Voice & Context | Turn-by-turn transcripts, language codes, AI prompts |
| 16 | `audio_segments` | Voice & Context | Audio metadata, SNR/clipping metrics, storage paths |
| 17 | `evidence_items` | Evidence & Graph | Uploaded photos, audio, PDFs, forms, SHA-256 hashes, quality indicators |
| 18 | `evidence_processing_jobs` | Evidence & Graph | Async OCR/VLM/ASR job state and error telemetry |
| 19 | `extracted_observations` | Evidence & Graph | Raw & normalized values, units, extraction method, `supersedes_id` lineage |
| 20 | `observation_evidence_links` | Evidence & Graph | Typed graph edges (`EXTRACTED_FROM`, `SUPPORTS`, `CONTRADICTS`) with source locations |
| 21 | `validation_runs` | Reality Check | Execution session metadata per validation pass |
| 22 | `validation_results` | Reality Check | Per-rule deterministic output (`passed`, `failed`, `insufficient_evidence`, etc.) |
| 23 | `contradictions` | Reality Check | Detected cross-modal or cross-turn conflicts and severity |
| 24 | `contradiction_members` | Reality Check | Conflicting `extracted_observations` and `evidence_items` |
| 25 | `clarification_requests` | Reality Check | Targeted questions and corrective action prompts |
| 26 | `clarification_responses` | Reality Check | Worker replies and linked replacement evidence |
| 27 | `escalations` | Authority Guard | Authority-boundary triggers and escalation packages |
| 28 | `dossiers` | Reporting & Review | Dossier identity per task instance |
| 29 | `dossier_versions` | Reporting & Review | Immutable JSON snapshot, manifest hash, PDF storage path |
| 30 | `reviews` | Reporting & Review | Authorized human reviewer outcomes and rationale |
| 31 | `review_comments` | Reporting & Review | Field-level and evidence-level collaboration threads |
| 32 | `audit_events` | Governance | Append-oriented, hash-chained audit trail |
| 33 | `notifications` | Governance | Task, clarification, escalation, and review notifications |
| 34 | `sync_operations` | Offline Sync | Client idempotency keys and optimistic concurrency status |
| 35 | `model_registry` | AI Telemetry | Configured ASR/VLM/LLM/OCR provider versions & pricing metadata |
| 36 | `inference_events` | AI Telemetry | Model latency, token/duration usage, failure status |
| 37 | `evaluation_datasets` | KARMA Labs | Permitted benchmark manifests with license/consent metadata |
| 38 | `evaluation_cases` | KARMA Labs | Individual test scenarios (including stress & held-out cases) |
| 39 | `evaluation_runs` | KARMA Labs | Reproducible benchmark runs (Proposed vs Baselines A/B/C & ablations) |
| 40 | `evaluation_results` | KARMA Labs | Case-level extraction, contradiction, speech, and safety outcomes |
| 41 | `cost_events` | AI Telemetry | Measured/estimated cost attribution per task, evidence item, and run |

## 3. Private Storage Buckets

All buckets are configured with `public = false`. Access is mediated strictly via backend-generated signed URLs (`SIGNED_URL_TTL_SECONDS=300`):
- `karma-evidence-photos`
- `karma-evidence-audio`
- `karma-evidence-docs`
- `karma-evidence-processed`
- `karma-dossiers`
- `karma-eval-datasets`
