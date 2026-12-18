# Workflow State Machine — KARMA AI

## 1. Task Lifecycle State Machine

All task lifecycle transitions are enforced deterministically in `services/workflow/state_machine.py`. Neither the frontend client nor an LLM may set arbitrary task states.

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> ASSIGNED: assign_worker
    ASSIGNED --> IN_PROGRESS: start_task
    IN_PROGRESS --> AWAITING_EVIDENCE: missing_required_evidence
    IN_PROGRESS --> AWAITING_CLARIFICATION: contradiction_or_ambiguity
    IN_PROGRESS --> VALIDATING: run_validation
    AWAITING_EVIDENCE --> IN_PROGRESS: evidence_uploaded
    AWAITING_CLARIFICATION --> IN_PROGRESS: clarification_submitted
    VALIDATING --> AWAITING_EVIDENCE: missing_fields_or_evidence
    VALIDATING --> AWAITING_CLARIFICATION: blocking_contradiction
    VALIDATING --> DOCUMENTATION_COMPLETE: all_required_passed
    VALIDATING --> READY_FOR_REVIEW: incomplete_with_disclosure_or_escalation
    DOCUMENTATION_COMPLETE --> READY_FOR_REVIEW: generate_dossier
    READY_FOR_REVIEW --> SUBMITTED: submit_for_review
    SUBMITTED --> UNDER_REVIEW: reviewer_opened
    UNDER_REVIEW --> CLARIFICATION_REQUESTED: reviewer_requests_clarification
    UNDER_REVIEW --> REVIEW_RECORDED: reviewer_records_outcome
    CLARIFICATION_REQUESTED --> RESUBMITTED: worker_resubmits
    RESUBMITTED --> UNDER_REVIEW: reviewer_reopens
    REVIEW_RECORDED --> ARCHIVED: archive_task
```

## 2. Separate Issue Lifecycle States

Multiple unresolved issues (missing evidence, unreadable quality, contradictions, escalations) may coexist on a single task independently of the task's primary lifecycle state:

- `OPEN` — Detected by Quality Gate, Contradiction Engine, or Authority Boundary.
- `AWAITING_WORKER` — Clarification question queued or presented to worker.
- `WORKER_RESPONDED` — Worker provided new evidence or statement; awaiting re-validation.
- `ESCALATED` — Forwarded to qualified human reviewer due to authority boundary or blocking conflict.
- `RESOLVED_VERIFIED` — Deterministic re-validation passed or authorized human reviewer recorded resolution.
- `UNRESOLVED_DISCLOSED` — Protocol permits submission with explicit disclosure in dossier.

## 3. Adaptive Question Planner Priority

When selecting the next prompt for `KARMA Field`, the deterministic planner ranks open requirements using:
1. Blocking authority escalation or safety boundary refusal (immediate disclosure).
2. Unreadable evidence on a mandatory step (prompt immediate retake while worker is on site).
3. Blocking cross-modal contradiction (`severity == blocking` or `major`).
4. Missing mandatory field/evidence for the current checklist step (ordered by `step_order`).
5. Low-confidence or unconfirmed candidate extraction (`requires_confirmation == true`).
6. Optional steps or supplementary notes.
