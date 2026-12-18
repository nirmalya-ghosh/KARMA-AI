# Deterministic Validation & Calculation Engine — KARMA AI

## 1. Safe Typed Rule DSL

All validation rules execute inside a deterministic Python interpreter (`services/validation/rules.py`). Arbitrary Python or JavaScript code in protocols is strictly forbidden.

Supported rule types:
- `required`: Field must have a confirmed/active non-null observation linked to >=1 valid evidence item.
- `range`: Numeric/Decimal value must fall within `[min, max]` after permitted unit conversion.
- `allowed_values`: Value must match an explicit enumeration.
- `cross_field_equality` / `exact_match`: Exact equality across two fields or cross-modal observations (no fuzzy matching for identifiers/serial numbers).
- `conditional_required`: If condition `C` holds on field `A`, field `B` becomes mandatory.
- `evidence_required`: At least `min_count` quality-passing evidence items of `media_type` exist for step.
- `calculation`: Deterministic `Decimal` arithmetic (`+`, `-`, `*`, `/`) with division-by-zero protection, explicit unit tracking, and defined rounding (`ROUND_HALF_UP`).
- `escalation_trigger`: Deterministic condition generating an `escalations` record.

## 2. Rule Execution Semantics

```mermaid
flowchart LR
    Inputs["Confirmed & Extracted Observations"] --> CheckMissing{"Inputs Present?"}
    CheckMissing -->|No| Insuff["Result: insufficient_evidence"]
    CheckMissing -->|Yes| CheckConflict{"Open Contradiction on Input?"}
    CheckConflict -->|Yes| Clarify["Result: requires_clarification"]
    CheckConflict -->|No| EvalRule["Safe Rule Evaluator (Decimal / Exact / Range)"]
    EvalRule -->|Pass| Passed["Result: passed"]
    EvalRule -->|Fail| EscalateCheck{"Escalation Trigger?"}
    EscalateCheck -->|Yes| Escalate["Result: requires_expert_review"]
    EscalateCheck -->|No| Failed["Result: failed"]
```

A rule is **never** marked `passed` when any required input observation or supporting evidence is missing.
