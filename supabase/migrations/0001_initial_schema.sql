-- ==============================================================================
-- KARMA AI — Initial PostgreSQL Schema (41 Normalized Tables)
-- Target: Supabase PostgreSQL 17
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Trigger helper for updated_at timestamps
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 1. organizations
CREATE TABLE public.organizations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL,
  slug TEXT NOT NULL UNIQUE,
  settings JSONB NOT NULL DEFAULT '{}'::jsonb,
  retention_days INTEGER NOT NULL DEFAULT 365 CHECK (retention_days > 0),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 2. profiles
CREATE TABLE public.profiles (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  full_name TEXT NOT NULL,
  preferred_language TEXT NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('bn', 'hi', 'or', 'en')),
  accessibility_prefs JSONB NOT NULL DEFAULT '{"simple_language": false, "speech_rate": 1.0, "text_size": "normal"}'::jsonb,
  consent_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. memberships
CREATE TABLE public.memberships (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('worker', 'reviewer', 'supervisor', 'org_admin', 'eval_engineer', 'platform_admin')),
  is_active BOOLEAN NOT NULL DEFAULT true,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (organization_id, user_id, role)
);

-- 4. teams
CREATE TABLE public.teams (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  description TEXT,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (organization_id, name)
);

-- 5. protocols
CREATE TABLE public.protocols (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  protocol_key TEXT NOT NULL,
  title TEXT NOT NULL,
  source_type TEXT NOT NULL CHECK (source_type IN ('synthetic', 'official')),
  is_locked BOOLEAN NOT NULL DEFAULT false,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (organization_id, protocol_key)
);

-- 6. protocol_versions
CREATE TABLE public.protocol_versions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  protocol_id UUID NOT NULL REFERENCES public.protocols(id) ON DELETE CASCADE,
  semver TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('draft', 'validated', 'published', 'deprecated', 'archived')),
  definition_json JSONB NOT NULL,
  authority_config JSONB NOT NULL DEFAULT '{"allow_professional_certification": false}'::jsonb,
  published_at TIMESTAMPTZ,
  published_by UUID REFERENCES public.profiles(id),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (protocol_id, semver)
);

-- 7. checklist_steps
CREATE TABLE public.checklist_steps (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  protocol_version_id UUID NOT NULL REFERENCES public.protocol_versions(id) ON DELETE CASCADE,
  step_key TEXT NOT NULL,
  step_order INTEGER NOT NULL CHECK (step_order > 0),
  title TEXT NOT NULL,
  guidance TEXT NOT NULL,
  is_required BOOLEAN NOT NULL DEFAULT true,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (protocol_version_id, step_key)
);

-- 8. field_definitions
CREATE TABLE public.field_definitions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  protocol_version_id UUID NOT NULL REFERENCES public.protocol_versions(id) ON DELETE CASCADE,
  checklist_step_id UUID NOT NULL REFERENCES public.checklist_steps(id) ON DELETE CASCADE,
  field_key TEXT NOT NULL,
  label TEXT NOT NULL,
  data_type TEXT NOT NULL CHECK (data_type IN ('string', 'number', 'decimal', 'boolean', 'enum', 'date')),
  unit TEXT,
  allowed_units JSONB NOT NULL DEFAULT '[]'::jsonb,
  allowed_values JSONB NOT NULL DEFAULT '[]'::jsonb,
  is_required BOOLEAN NOT NULL DEFAULT true,
  evidence_required BOOLEAN NOT NULL DEFAULT true,
  exact_match_required BOOLEAN NOT NULL DEFAULT false,
  requires_confirmation BOOLEAN NOT NULL DEFAULT false,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (protocol_version_id, field_key)
);

-- 9. evidence_requirements
CREATE TABLE public.evidence_requirements (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  protocol_version_id UUID NOT NULL REFERENCES public.protocol_versions(id) ON DELETE CASCADE,
  checklist_step_id UUID NOT NULL REFERENCES public.checklist_steps(id) ON DELETE CASCADE,
  requirement_key TEXT NOT NULL,
  media_type TEXT NOT NULL CHECK (media_type IN ('image', 'audio', 'document')),
  min_count INTEGER NOT NULL DEFAULT 1 CHECK (min_count >= 0),
  quality_checks JSONB NOT NULL DEFAULT '[]'::jsonb,
  description TEXT,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (protocol_version_id, requirement_key)
);

-- 10. validation_rules
CREATE TABLE public.validation_rules (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  protocol_version_id UUID NOT NULL REFERENCES public.protocol_versions(id) ON DELETE CASCADE,
  rule_key TEXT NOT NULL,
  rule_version TEXT NOT NULL DEFAULT '1.0.0',
  rule_type TEXT NOT NULL,
  severity TEXT NOT NULL CHECK (severity IN ('informational', 'minor', 'major', 'blocking', 'requires_expert_review')),
  rule_spec JSONB NOT NULL,
  description TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (protocol_version_id, rule_key)
);

-- 11. task_instances
CREATE TABLE public.task_instances (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  protocol_version_id UUID NOT NULL REFERENCES public.protocol_versions(id),
  team_id UUID REFERENCES public.teams(id),
  task_code TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT,
  lifecycle_state TEXT NOT NULL CHECK (lifecycle_state IN (
    'CREATED', 'ASSIGNED', 'IN_PROGRESS', 'AWAITING_EVIDENCE', 'AWAITING_CLARIFICATION',
    'VALIDATING', 'DOCUMENTATION_COMPLETE', 'READY_FOR_REVIEW', 'SUBMITTED',
    'UNDER_REVIEW', 'CLARIFICATION_REQUESTED', 'RESUBMITTED', 'REVIEW_RECORDED', 'ARCHIVED'
  )),
  current_step_key TEXT,
  due_at TIMESTAMPTZ,
  last_synced_at TIMESTAMPTZ,
  version INTEGER NOT NULL DEFAULT 1,
  created_by UUID REFERENCES public.profiles(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (organization_id, task_code)
);

-- 12. task_assignments
CREATE TABLE public.task_assignments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL REFERENCES public.task_instances(id) ON DELETE CASCADE,
  assignee_id UUID NOT NULL REFERENCES public.profiles(id),
  assignment_role TEXT NOT NULL CHECK (assignment_role IN ('worker', 'reviewer', 'supervisor')),
  assigned_by UUID REFERENCES public.profiles(id),
  is_active BOOLEAN NOT NULL DEFAULT true,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (task_instance_id, assignee_id, assignment_role)
);

-- 13. task_step_states
CREATE TABLE public.task_step_states (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL REFERENCES public.task_instances(id) ON DELETE CASCADE,
  step_key TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending', 'in_progress', 'completed', 'needs_clarification', 'blocked', 'requires_expert_review')),
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (task_instance_id, step_key)
);

-- 14. conversations
CREATE TABLE public.conversations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL REFERENCES public.task_instances(id) ON DELETE CASCADE,
  worker_id UUID NOT NULL REFERENCES public.profiles(id),
  active_language TEXT NOT NULL DEFAULT 'en',
  task_memory JSONB NOT NULL DEFAULT '{}'::jsonb,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 15. conversation_messages
CREATE TABLE public.conversation_messages (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
  sender_role TEXT NOT NULL CHECK (sender_role IN ('worker', 'assistant', 'system')),
  raw_text TEXT NOT NULL,
  repaired_text TEXT,
  detected_language TEXT,
  step_key TEXT,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 16. evidence_items (defined before audio_segments so audio_segments can reference it)
CREATE TABLE public.evidence_items (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL REFERENCES public.task_instances(id) ON DELETE CASCADE,
  step_key TEXT,
  uploader_id UUID NOT NULL REFERENCES public.profiles(id),
  source_type TEXT NOT NULL CHECK (source_type IN ('camera', 'image_upload', 'audio_note', 'document_upload', 'form', 'text_note')),
  mime_type TEXT NOT NULL,
  file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes >= 0),
  storage_bucket TEXT NOT NULL,
  storage_path TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  perceptual_hash TEXT,
  processing_status TEXT NOT NULL DEFAULT 'pending' CHECK (processing_status IN ('pending', 'processing', 'completed', 'quality_rejected', 'failed')),
  quality_indicators JSONB NOT NULL DEFAULT '{}'::jsonb,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  captured_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 17. audio_segments
CREATE TABLE public.audio_segments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  conversation_message_id UUID REFERENCES public.conversation_messages(id) ON DELETE SET NULL,
  evidence_item_id UUID REFERENCES public.evidence_items(id) ON DELETE CASCADE,
  duration_ms INTEGER CHECK (duration_ms >= 0),
  sample_rate_hz INTEGER,
  snr_db NUMERIC(6,2),
  clipping_detected BOOLEAN NOT NULL DEFAULT false,
  transcript_segments JSONB NOT NULL DEFAULT '[]'::jsonb,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 18. evidence_processing_jobs
CREATE TABLE public.evidence_processing_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  evidence_item_id UUID NOT NULL REFERENCES public.evidence_items(id) ON DELETE CASCADE,
  job_type TEXT NOT NULL CHECK (job_type IN ('quality_gate', 'ocr', 'vision_extract', 'asr')),
  status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'succeeded', 'failed')),
  provider_name TEXT,
  model_version TEXT,
  error_message TEXT,
  started_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 19. extracted_observations
CREATE TABLE public.extracted_observations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL REFERENCES public.task_instances(id) ON DELETE CASCADE,
  field_key TEXT NOT NULL,
  raw_value TEXT,
  normalized_value TEXT,
  unit TEXT,
  observation_origin TEXT NOT NULL CHECK (observation_origin IN ('directly_observed', 'worker_reported', 'ai_extracted', 'deterministic_calculated', 'human_entered')),
  extraction_status TEXT NOT NULL CHECK (extraction_status IN ('candidate', 'confirmed', 'superseded', 'rejected')),
  confidence NUMERIC(5,4),
  confidence_method TEXT NOT NULL DEFAULT 'unavailable' CHECK (confidence_method IN ('provider_reported', 'calibrated', 'rule_sufficiency', 'unavailable')),
  requires_confirmation BOOLEAN NOT NULL DEFAULT false,
  model_version TEXT,
  limitations JSONB NOT NULL DEFAULT '[]'::jsonb,
  supersedes_id UUID REFERENCES public.extracted_observations(id),
  created_by UUID REFERENCES public.profiles(id),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 20. observation_evidence_links
CREATE TABLE public.observation_evidence_links (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  observation_id UUID NOT NULL REFERENCES public.extracted_observations(id) ON DELETE CASCADE,
  evidence_item_id UUID NOT NULL REFERENCES public.evidence_items(id) ON DELETE CASCADE,
  relationship_type TEXT NOT NULL CHECK (relationship_type IN ('EXTRACTED_FROM', 'SUPPORTS', 'CONTRADICTS')),
  source_location JSONB NOT NULL DEFAULT '{}'::jsonb,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (observation_id, evidence_item_id, relationship_type)
);

-- 21. validation_runs
CREATE TABLE public.validation_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL REFERENCES public.task_instances(id) ON DELETE CASCADE,
  protocol_version_id UUID NOT NULL REFERENCES public.protocol_versions(id),
  triggered_by UUID REFERENCES public.profiles(id),
  overall_status TEXT NOT NULL CHECK (overall_status IN ('passed', 'failed', 'incomplete', 'requires_clarification', 'requires_expert_review')),
  readiness_metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 22. validation_results
CREATE TABLE public.validation_results (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  validation_run_id UUID NOT NULL REFERENCES public.validation_runs(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL REFERENCES public.task_instances(id) ON DELETE CASCADE,
  rule_key TEXT NOT NULL,
  rule_version TEXT NOT NULL,
  input_field_keys JSONB NOT NULL DEFAULT '[]'::jsonb,
  input_values JSONB NOT NULL DEFAULT '{}'::jsonb,
  supporting_evidence_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
  result_status TEXT NOT NULL CHECK (result_status IN ('passed', 'failed', 'not_evaluated', 'insufficient_evidence', 'requires_clarification', 'requires_expert_review')),
  explanation TEXT NOT NULL,
  failure_reason TEXT,
  corrective_action TEXT,
  executed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 23. contradictions
CREATE TABLE public.contradictions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL REFERENCES public.task_instances(id) ON DELETE CASCADE,
  field_key TEXT NOT NULL,
  severity TEXT NOT NULL CHECK (severity IN ('informational', 'minor', 'major', 'blocking', 'requires_expert_review')),
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'awaiting_clarification', 'resolved', 'unresolved_disclosed')),
  description TEXT NOT NULL,
  resolution_rationale TEXT,
  resolved_by UUID REFERENCES public.profiles(id),
  resolved_at TIMESTAMPTZ,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 24. contradiction_members
CREATE TABLE public.contradiction_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  contradiction_id UUID NOT NULL REFERENCES public.contradictions(id) ON DELETE CASCADE,
  observation_id UUID NOT NULL REFERENCES public.extracted_observations(id) ON DELETE CASCADE,
  evidence_item_id UUID REFERENCES public.evidence_items(id) ON DELETE SET NULL,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (contradiction_id, observation_id)
);

-- 25. clarification_requests
CREATE TABLE public.clarification_requests (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL REFERENCES public.task_instances(id) ON DELETE CASCADE,
  issue_type TEXT NOT NULL CHECK (issue_type IN ('missing_info', 'contradiction', 'unreadable_evidence', 'low_confidence', 'validation_failure', 'reviewer_request')),
  field_key TEXT,
  contradiction_id UUID REFERENCES public.contradictions(id) ON DELETE SET NULL,
  question_text TEXT NOT NULL,
  why_it_matters TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'responded', 'resolved', 'unavailable_disclosed')),
  requested_by UUID REFERENCES public.profiles(id),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 26. clarification_responses
CREATE TABLE public.clarification_responses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  clarification_request_id UUID NOT NULL REFERENCES public.clarification_requests(id) ON DELETE CASCADE,
  responder_id UUID NOT NULL REFERENCES public.profiles(id),
  response_text TEXT NOT NULL,
  replacement_evidence_id UUID REFERENCES public.evidence_items(id),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 27. escalations
CREATE TABLE public.escalations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL REFERENCES public.task_instances(id) ON DELETE CASCADE,
  trigger_type TEXT NOT NULL CHECK (trigger_type IN ('authority_boundary', 'protocol_rule', 'blocking_contradiction', 'worker_request')),
  reason TEXT NOT NULL,
  escalation_package JSONB NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'assigned', 'resolved')),
  escalated_by UUID REFERENCES public.profiles(id),
  assigned_reviewer_id UUID REFERENCES public.profiles(id),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 28. dossiers
CREATE TABLE public.dossiers (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID NOT NULL UNIQUE REFERENCES public.task_instances(id) ON DELETE CASCADE,
  latest_version_number INTEGER NOT NULL DEFAULT 0,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 29. dossier_versions
CREATE TABLE public.dossier_versions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  dossier_id UUID NOT NULL REFERENCES public.dossiers(id) ON DELETE CASCADE,
  version_number INTEGER NOT NULL CHECK (version_number > 0),
  protocol_version_id UUID NOT NULL REFERENCES public.protocol_versions(id),
  dossier_payload JSONB NOT NULL,
  content_hash TEXT NOT NULL,
  evidence_manifest_hash TEXT NOT NULL,
  pdf_storage_path TEXT,
  generated_by UUID REFERENCES public.profiles(id),
  generated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (dossier_id, version_number)
);

-- 30. reviews
CREATE TABLE public.reviews (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  dossier_id UUID NOT NULL REFERENCES public.dossiers(id) ON DELETE CASCADE,
  dossier_version_id UUID NOT NULL REFERENCES public.dossier_versions(id),
  reviewer_id UUID NOT NULL REFERENCES public.profiles(id),
  outcome TEXT NOT NULL CHECK (outcome IN ('in_progress', 'clarification_requested', 'documentation_accepted', 'escalated_specialist', 'rejected_incomplete')),
  human_rationale TEXT,
  reviewed_at TIMESTAMPTZ,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 31. review_comments
CREATE TABLE public.review_comments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  dossier_id UUID NOT NULL REFERENCES public.dossiers(id) ON DELETE CASCADE,
  author_id UUID NOT NULL REFERENCES public.profiles(id),
  target_type TEXT NOT NULL CHECK (target_type IN ('dossier', 'field', 'evidence', 'contradiction')),
  target_id TEXT,
  comment_text TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 32. audit_events (append-oriented with SHA-256 chain)
CREATE TABLE public.audit_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  actor_id UUID,
  actor_type TEXT NOT NULL CHECK (actor_type IN ('user', 'system', 'ai_component')),
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  action TEXT NOT NULL,
  entity_version INTEGER,
  correlation_id TEXT NOT NULL,
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  prev_event_hash TEXT,
  event_hash TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 33. notifications
CREATE TABLE public.notifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  recipient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  notification_type TEXT NOT NULL,
  title TEXT NOT NULL,
  body_preview TEXT NOT NULL,
  entity_type TEXT,
  entity_id TEXT,
  is_read BOOLEAN NOT NULL DEFAULT false,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 34. sync_operations
CREATE TABLE public.sync_operations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES public.profiles(id),
  idempotency_key TEXT NOT NULL,
  operation_type TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('pending', 'applied', 'conflict', 'failed')),
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (organization_id, idempotency_key)
);

-- 35. model_registry
CREATE TABLE public.model_registry (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID REFERENCES public.organizations(id) ON DELETE CASCADE,
  provider_name TEXT NOT NULL,
  model_name TEXT NOT NULL,
  capability TEXT NOT NULL CHECK (capability IN ('asr', 'tts', 'vision_extract', 'ocr', 'text_llm', 'translation')),
  is_enabled BOOLEAN NOT NULL DEFAULT true,
  pricing_config JSONB NOT NULL DEFAULT '{}'::jsonb,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (provider_name, model_name, capability)
);

-- 36. inference_events
CREATE TABLE public.inference_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID REFERENCES public.task_instances(id) ON DELETE SET NULL,
  model_registry_id UUID REFERENCES public.model_registry(id) ON DELETE SET NULL,
  provider_name TEXT NOT NULL,
  model_name TEXT NOT NULL,
  capability TEXT NOT NULL,
  latency_ms INTEGER NOT NULL CHECK (latency_ms >= 0),
  input_tokens INTEGER DEFAULT 0,
  output_tokens INTEGER DEFAULT 0,
  audio_duration_ms INTEGER DEFAULT 0,
  succeeded BOOLEAN NOT NULL DEFAULT true,
  error_code TEXT,
  correlation_id TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 37. evaluation_datasets
CREATE TABLE public.evaluation_datasets (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  dataset_key TEXT NOT NULL,
  name TEXT NOT NULL,
  source_provenance TEXT NOT NULL,
  license_or_permission TEXT NOT NULL,
  split TEXT NOT NULL CHECK (split IN ('dev', 'held_out', 'stress')),
  known_limitations TEXT,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (organization_id, dataset_key)
);

-- 38. evaluation_cases
CREATE TABLE public.evaluation_cases (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  dataset_id UUID NOT NULL REFERENCES public.evaluation_datasets(id) ON DELETE CASCADE,
  case_key TEXT NOT NULL,
  category TEXT NOT NULL,
  language TEXT NOT NULL,
  is_synthetic BOOLEAN NOT NULL DEFAULT true,
  input_payload JSONB NOT NULL,
  ground_truth JSONB NOT NULL,
  expected_behavior TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (dataset_id, case_key)
);

-- 39. evaluation_runs
CREATE TABLE public.evaluation_runs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  dataset_id UUID NOT NULL REFERENCES public.evaluation_datasets(id) ON DELETE CASCADE,
  system_variant TEXT NOT NULL CHECK (system_variant IN ('baseline_a_manual', 'baseline_b_form', 'baseline_c_generic_ai', 'karma_full', 'ablation_no_contradiction', 'ablation_no_deterministic', 'ablation_no_speech_repair', 'ablation_no_grounding', 'ablation_no_clarification')),
  config JSONB NOT NULL DEFAULT '{}'::jsonb,
  aggregate_metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
  status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'completed', 'failed')),
  started_by UUID REFERENCES public.profiles(id),
  completed_at TIMESTAMPTZ,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 40. evaluation_results
CREATE TABLE public.evaluation_results (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  evaluation_run_id UUID NOT NULL REFERENCES public.evaluation_runs(id) ON DELETE CASCADE,
  evaluation_case_id UUID NOT NULL REFERENCES public.evaluation_cases(id) ON DELETE CASCADE,
  passed BOOLEAN NOT NULL,
  metrics JSONB NOT NULL,
  actual_output JSONB NOT NULL,
  failure_reason TEXT,
  latency_ms INTEGER NOT NULL DEFAULT 0,
  cost_usd NUMERIC(10,6) NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (evaluation_run_id, evaluation_case_id)
);

-- 41. cost_events
CREATE TABLE public.cost_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  task_instance_id UUID REFERENCES public.task_instances(id) ON DELETE SET NULL,
  inference_event_id UUID REFERENCES public.inference_events(id) ON DELETE SET NULL,
  cost_category TEXT NOT NULL CHECK (cost_category IN ('asr', 'tts', 'vlm', 'ocr', 'llm', 'storage', 'compute')),
  cost_basis TEXT NOT NULL CHECK (cost_basis IN ('billed', 'estimated')),
  amount_usd NUMERIC(12,6) NOT NULL CHECK (amount_usd >= 0),
  usage_units JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Indexes for critical foreign keys and query paths
CREATE INDEX idx_memberships_user ON public.memberships(user_id, organization_id);
CREATE INDEX idx_tasks_org_state ON public.task_instances(organization_id, lifecycle_state);
CREATE INDEX idx_task_assignments_assignee ON public.task_assignments(assignee_id, is_active);
CREATE INDEX idx_evidence_task ON public.evidence_items(task_instance_id, content_hash);
CREATE INDEX idx_observations_task_field ON public.extracted_observations(task_instance_id, field_key, extraction_status);
CREATE INDEX idx_contradictions_task ON public.contradictions(task_instance_id, status);
CREATE INDEX idx_audit_org_created ON public.audit_events(organization_id, created_at DESC);
CREATE INDEX idx_notifications_recipient ON public.notifications(recipient_id, is_read);
CREATE INDEX idx_eval_results_run ON public.evaluation_results(evaluation_run_id, passed);
