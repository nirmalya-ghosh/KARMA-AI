# API Reference — KARMA AI (`/api/v1`)

All endpoints return JSON and emit machine-readable errors:
```json
{
  "error": {
    "code": "AUTHORITY_BOUNDARY_ESCALATED",
    "message": "Professional safety certification cannot be performed by AI.",
    "correlation_id": "req_01J...",
    "details": {}
  }
}
```

## 1. Tasks
- `GET /api/v1/tasks` — List organization-scoped tasks (filtered by role assignment).
- `POST /api/v1/tasks` — Create task instance pinned to a published `protocol_version_id` (`supervisor` / `org_admin`).
- `GET /api/v1/tasks/{id}` — Task detail, protocol summary, readiness indicators.
- `POST /api/v1/tasks/{id}/start` — Transition `ASSIGNED -> IN_PROGRESS`.
- `POST /api/v1/tasks/{id}/pause` — Persist pause timestamp and conversation checkpoint.
- `POST /api/v1/tasks/{id}/resume` — Resume task and return Adaptive Question Planner next prompt.
- `GET /api/v1/tasks/{id}/state` — Full persistent workflow state, readiness metrics, open issues.
- `GET /api/v1/tasks/{id}/checklist` — Checklist steps with captured observations, evidence, and validation results.
- `POST /api/v1/tasks/{id}/submit` — Validate readiness and submit dossier for expert review (`READY_FOR_REVIEW -> SUBMITTED`).

## 2. Conversations & Voice
- `POST /api/v1/tasks/{id}/conversations` — Create or fetch active task conversation.
- `GET /api/v1/conversations/{id}` — Conversation state and message history.
- `POST /api/v1/conversations/{id}/messages` — Process worker text turn (or allowlisted voice command) through orchestrator.
- `POST /api/v1/conversations/{id}/audio` — Upload audio segment, run preprocessing + ASR + Voice Repair + extraction.
- `GET /api/v1/conversations/{id}/events` — SSE stream for transcription, extraction, validation, and workflow events.

## 3. Evidence
- `POST /api/v1/tasks/{id}/evidence/upload-intent` — Validate file type/size and issue upload target.
- `POST /api/v1/tasks/{id}/evidence` — Persist evidence metadata, SHA-256 hash, duplicate check, and trigger processing.
- `GET /api/v1/tasks/{id}/evidence` — List evidence items for task.
- `GET /api/v1/evidence/{id}` — Evidence metadata, quality gate results, linked observations.
- `POST /api/v1/evidence/{id}/process` — Re-run OCR/VLM/quality pipeline.
- `GET /api/v1/evidence/{id}/processing-status` — Async processing job status.
- `GET /api/v1/evidence/{id}/access-url` — Generate short-lived signed URL (RBAC checked).

## 4. Observations & Provenance
- `GET /api/v1/tasks/{id}/observations` — List extracted & worker-reported observations.
- `POST /api/v1/tasks/{id}/observations` — Record candidate observation linked to `source_evidence_ids`.
- `POST /api/v1/observations/{id}/confirm` — Confirm ambiguous value or unit.
- `POST /api/v1/observations/{id}/correct` — Record superseding value while preserving original history (`SUPERSEDES`).
- `GET /api/v1/observations/{id}/provenance` — Full Evidence Knowledge Graph neighborhood for field.

## 5. Validation & Reality Check
- `POST /api/v1/tasks/{id}/validate` — Execute deterministic rule engine, calculations, and contradiction detector.
- `GET /api/v1/tasks/{id}/validation-results` — Latest rule-by-rule evaluation with inputs and explanations.
- `GET /api/v1/tasks/{id}/contradictions` — Detected conflicts with member evidence.
- `GET /api/v1/tasks/{id}/missing-requirements` — Missing fields, evidence, and confirmations.

## 6. Clarifications
- `GET /api/v1/tasks/{id}/clarifications` — Open and resolved clarification requests.
- `POST /api/v1/clarifications/{id}/respond` — Submit worker clarification or replacement evidence.
- `POST /api/v1/clarifications/{id}/resolve` — Mark clarification resolved after re-validation.

## 7. Dossiers
- `POST /api/v1/tasks/{id}/dossiers` — Build immutable `dossier_versions` snapshot from persisted data.
- `GET /api/v1/dossiers/{id}` — Fetch dossier summary and latest version.
- `GET /api/v1/dossiers/{id}/versions` — List immutable dossier snapshots.
- `GET /api/v1/dossiers/{id}/export` — Export `json`, `csv`, or `pdf` (`?format=pdf|json|csv`).
- `GET /api/v1/dossiers/{id}/evidence-manifest` — Cryptographic manifest of all linked evidence hashes.

## 8. Review (`KARMA Review`)
- `GET /api/v1/reviews/queue` — Reviewer queue filtered by status and blocking severity.
- `POST /api/v1/dossiers/{id}/reviews` — Open/claim review (`SUBMITTED -> UNDER_REVIEW`).
- `POST /api/v1/dossiers/{id}/comments` — Add field-level or evidence-level reviewer comment.
- `POST /api/v1/dossiers/{id}/request-clarification` — Return task to worker (`CLARIFICATION_REQUESTED`).
- `POST /api/v1/dossiers/{id}/record-outcome` — Record authorized human review outcome (`REVIEW_RECORDED`).

## 9. Protocols (`KARMA Studio`)
- `GET /api/v1/protocols` — List protocols (`source_type`, active version).
- `POST /api/v1/protocols` — Create protocol shell (`org_admin` / `platform_admin` only; blocked when `KARMA_COMPETITION_LOCK=true` for non-admins).
- `GET /api/v1/protocols/{id}` — Protocol and version history.
- `POST /api/v1/protocols/{id}/versions` — Create draft protocol version.
- `POST /api/v1/protocol-versions/{id}/validate` — Validate schema, DAG, and rule syntax.
- `POST /api/v1/protocol-versions/{id}/publish` — Publish immutable protocol version.

## 10. Evaluation (`KARMA Labs`)
- `GET /api/v1/evaluation/datasets` — Permitted dataset manifests.
- `POST /api/v1/evaluation/runs` — Launch reproducible evaluation run (Proposed vs Baselines / Ablation).
- `GET /api/v1/evaluation/runs/{id}` — Run metrics, confusion matrix, latency & cost breakdown.
- `GET /api/v1/evaluation/runs/{id}/results` — Case-level outcomes and failure cases.
- `GET /api/v1/evaluation/metrics` — Aggregated benchmark history from persisted runs.

## 11. System & Streaming Events
- `GET /api/v1/health` — Liveness probe.
- `GET /api/v1/ready` — Readiness probe (DB + storage + provider checks).
- `GET /api/v1/system/status` — Service status, competition lock mode, active protocol.
- `GET /api/v1/system/providers` — Configured AI/speech adapter health (no secrets).

### Streaming Event Types (SSE)
`speech.transcription.partial`, `speech.transcription.completed`, `speech.clarification.required`, `evidence.upload.completed`, `evidence.processing.started`, `evidence.processing.completed`, `observation.extracted`, `observation.confirmed`, `validation.completed`, `contradiction.detected`, `clarification.created`, `workflow.state.changed`, `dossier.generated`, `review.requested`, `sync.completed`.
