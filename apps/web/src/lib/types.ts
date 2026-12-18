export interface KarmaTask {
  id: string;
  task_code: string;
  title: string;
  description?: string;
  lifecycle_state: string;
  current_step_key?: string;
  protocol_version_id: string;
}

export interface ProtocolField {
  id: string;
  label: string;
  type: string;
  required: boolean;
}

export interface ProtocolStep {
  id: string;
  step_order: number;
  title: string;
  guidance: string;
  fields: ProtocolField[];
}

export interface ProtocolRule {
  id: string;
  type: string;
  severity: string;
  description: string;
}

export interface ProtocolDefinition {
  protocol_id: string;
  version: string;
  title: string;
  source_type: "synthetic" | "official";
  steps: ProtocolStep[];
  rules: ProtocolRule[];
  authority?: {
    allow_professional_certification: boolean;
    prohibited_conclusions: string[];
  };
}

export interface ObservationRecord {
  id: string;
  field_key: string;
  raw_value?: string | null;
  normalized_value?: string | null;
  unit?: string | null;
  observation_origin: string;
  extraction_status: string;
  confidence?: number | null;
  confidence_method: string;
  source_evidence_ids?: string[];
}

export interface EvidenceRecord {
  id: string;
  step_key?: string | null;
  source_type: string;
  mime_type: string;
  content_hash: string;
  processing_status: string;
  ocr_text?: string;
  quality_indicators?: {
    guidance?: string;
    issues?: string[];
  };
}

export interface ContradictionRecord {
  id: string;
  field_key: string;
  severity: string;
  status: string;
  description: string;
}

export interface ClarificationRecord {
  id: string;
  field_key: string | null;
  question_text: string;
  why_it_matters: string;
  status: string;
}

export interface EscalationRecord {
  id: string;
  task_instance_id: string;
  trigger_type: string;
  reason: string;
  status: string;
}

export interface ValidationResultRecord {
  rule_key: string;
  result_status: string;
  explanation: string;
}

export interface ReadinessMetrics {
  mandatory_fields_completed?: number;
  mandatory_fields_total?: number;
  field_completion_ratio?: number;
}

export interface ConversationMessage {
  id: string;
  sender_role: "worker" | "assistant" | "system";
  raw_text: string;
  repaired_text?: string;
  detected_language?: string;
}

export interface TaskStateResponse {
  task: KarmaTask;
  protocol: ProtocolDefinition;
  observations: ObservationRecord[];
  evidence_items: EvidenceRecord[];
  contradictions: ContradictionRecord[];
  clarifications: ClarificationRecord[];
  escalations: EscalationRecord[];
  validation: {
    results: ValidationResultRecord[];
    readiness_metrics: ReadinessMetrics;
  };
  next_question: { prompt: string } | null;
}

export interface ReviewQueueItem {
  task: KarmaTask;
  dossier: { id: string } | null;
}

export interface AuditEventRecord {
  id: string;
  action: string;
  actor_type: string;
  event_hash: string;
  created_at: string;
}

export interface EvalDatasetRecord {
  id: string;
  name: string;
  known_limitations?: string;
}

export interface EvalRunRecord {
  id: string;
  system_variant: string;
  aggregate_metrics: {
    total_cases: number;
    overall_pass_rate: number;
    required_field_extraction_accuracy: number;
    evidence_coverage: number;
    contradiction_f1: number;
    unauthorized_conclusions_count: number;
    median_pipeline_latency_ms: number;
    p95_pipeline_latency_ms: number;
    estimated_cost_per_task_usd: number;
    contradiction_confusion_matrix?: {
      tp: number;
      fp: number;
      tn: number;
      fn: number;
    };
  };
}
