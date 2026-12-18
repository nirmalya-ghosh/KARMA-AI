# Evidence Knowledge Graph — KARMA AI

KARMA Trace exposes a relational Evidence Knowledge Graph backed by PostgreSQL tables (`task_instances`, `protocol_versions`, `checklist_steps`, `evidence_items`, `extracted_observations`, `observation_evidence_links`, `validation_results`, `contradictions`, `clarification_requests`, `reviews`, `escalations`, `dossier_versions`).

## Graph Relationships

| Edge Type | Source Entity | Target Entity | Purpose |
|---|---|---|---|
| `BELONGS_TO` | `checklist_steps` / `evidence_items` | `task_instances` | Task ownership & tenant scope |
| `REQUIRES` | `checklist_steps` | `field_definitions` / `evidence_requirements` | Protocol requirement lineage |
| `EXTRACTED_FROM` | `extracted_observations` | `evidence_items` | Exact source audio timestamp, PDF page, or image bounding box |
| `SUPPORTS` | `evidence_items` | `extracted_observations` | Corroborating evidence across modalities |
| `CONTRADICTS` | `extracted_observations` | `contradictions` | Conflicting values across voice, photo, or document |
| `VALIDATED_BY` | `extracted_observations` | `validation_results` | Deterministic rule execution inputs & outcomes |
| `SUPERSEDES` | `extracted_observations` (new) | `extracted_observations` (old) | Non-destructive correction lineage |
| `CLARIFIES` | `clarification_responses` | `clarification_requests` | Worker clarification provenance |
| `REVIEWED_BY` | `dossiers` | `reviews` | Authorized human reviewer actions |
| `INCLUDED_IN` | `extracted_observations` | `dossier_versions` | Snapshot provenance |
| `ESCALATED_TO` | `task_instances` | `escalations` | Authority-boundary escalation trail |

Every graph node in `KARMA Trace` corresponds 1:1 to a persisted PostgreSQL row—never synthetic UI-only nodes.
