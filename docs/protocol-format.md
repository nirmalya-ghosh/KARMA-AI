# Protocol Format Specification — KARMA AI

Because the official EY Techathon 7.0 Challenge II task pack is supplied separately by the organizers, KARMA AI uses a **version-controlled, configurable protocol architecture**.

## 1. Competition Lock & Synthetic Labeling Rules

- Every protocol declares `source_type`: either `"synthetic"` or `"official"`.
- Prior to receiving the organizer-issued task pack, KARMA AI operates on `protocols/synthetic-demo/field-unit-verification-v1.yaml` (`source_type: synthetic`), which is explicitly labeled across the UI, API, and exported PDF dossiers as a **synthetic development & testing protocol—not an official EY task**.
- When `KARMA_COMPETITION_LOCK=true`, ordinary workers cannot create, edit, or override protocol rules; every task instance remains pinned to its creation-time `protocol_version_id`.

## 2. Protocol Schema Sections

1. **Metadata:** `protocol_id`, `version` (SemVer), `status` (`draft | validated | published | deprecated | archived`), `source_type`, `title`, `description`, `source_documents`.
2. **Checklist Steps (`steps`):** Ordered steps (`id`, `step_order`, `title`, `guidance`, `required`, `fields`, `evidence_requirements`).
3. **Field Definitions (`fields`):** `id`, `label`, `type` (`string | number | decimal | boolean | enum | date`), `unit`, `allowed_units`, `required`, `requires_confirmation`, `exact_match_required` (disables fuzzy matching on serial/ID fields).
4. **Evidence Requirements (`evidence_requirements`):** `id`, `media_type` (`audio | image | document`), `min_count`, `quality_checks` (`blur`, `brightness`, `ocr_readability`, `snr`), `description`.
5. **Deterministic Rules (`rules`):** Safe typed rule DSL supporting `required`, `range`, `allowed_values`, `cross_field_equality`, `cross_modal_consistency`, `calculation`, `conditional_required`, and `escalation_trigger`.
6. **Authority Boundaries (`authority`):** `allow_professional_certification: false`, `prohibited_conclusions`, `escalation_triggers`, `refusal_template`.
7. **Dossier Output (`output`):** `format: task_completion_quality_dossier`, required sections, readiness formula weights.
