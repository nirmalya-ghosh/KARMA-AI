-- ==============================================================================
-- KARMA AI — Row Level Security (RLS) & Private Storage Buckets
-- ==============================================================================

-- Helper functions for tenant & role verification
CREATE OR REPLACE FUNCTION public.is_org_member(org_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.memberships m
    WHERE m.organization_id = org_id
      AND m.user_id = auth.uid()
      AND m.is_active = true
  );
$$;

CREATE OR REPLACE FUNCTION public.has_org_role(org_id UUID, allowed_roles TEXT[])
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT EXISTS (
    SELECT 1 FROM public.memberships m
    WHERE m.organization_id = org_id
      AND m.user_id = auth.uid()
      AND m.is_active = true
      AND m.role = ANY(allowed_roles)
  );
$$;

-- Enable RLS across all 41 tables
ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.teams ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.protocols ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.protocol_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.checklist_steps ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.field_definitions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evidence_requirements ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_rules ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.task_instances ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.task_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.task_step_states ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversation_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evidence_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audio_segments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evidence_processing_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.extracted_observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.observation_evidence_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.validation_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.contradictions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.contradiction_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.clarification_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.clarification_responses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.escalations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.dossiers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.dossier_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.review_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sync_operations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.model_registry ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.inference_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evaluation_datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evaluation_cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evaluation_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evaluation_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cost_events ENABLE ROW LEVEL SECURITY;

-- Profiles: users read/update only their own profile
CREATE POLICY profiles_self_read ON public.profiles FOR SELECT USING (id = auth.uid());
CREATE POLICY profiles_self_update ON public.profiles FOR UPDATE USING (id = auth.uid());

-- Organizations & Memberships
CREATE POLICY org_member_read ON public.organizations FOR SELECT USING (public.is_org_member(id));
CREATE POLICY memberships_org_read ON public.memberships FOR SELECT USING (public.is_org_member(organization_id));
CREATE POLICY memberships_admin_write ON public.memberships FOR ALL USING (public.has_org_role(organization_id, ARRAY['org_admin', 'platform_admin']));

-- Protocols: readable by org members; mutable only by org_admin / platform_admin
CREATE POLICY protocols_read ON public.protocols FOR SELECT USING (public.is_org_member(organization_id));
CREATE POLICY protocols_admin_write ON public.protocols FOR ALL USING (public.has_org_role(organization_id, ARRAY['org_admin', 'platform_admin']));

CREATE POLICY protocol_versions_read ON public.protocol_versions FOR SELECT USING (public.is_org_member(organization_id));
CREATE POLICY protocol_versions_admin_write ON public.protocol_versions FOR ALL USING (public.has_org_role(organization_id, ARRAY['org_admin', 'platform_admin']));

-- Tasks: workers see assigned tasks; supervisors/reviewers/admins see org tasks
CREATE POLICY task_instances_select ON public.task_instances FOR SELECT USING (
  public.has_org_role(organization_id, ARRAY['supervisor', 'org_admin', 'platform_admin', 'reviewer'])
  OR EXISTS (
    SELECT 1 FROM public.task_assignments ta
    WHERE ta.task_instance_id = id AND ta.assignee_id = auth.uid() AND ta.is_active = true
  )
);

-- Evidence: strict assignment or reviewer/supervisor scope (never public)
CREATE POLICY evidence_items_select ON public.evidence_items FOR SELECT USING (
  uploader_id = auth.uid()
  OR public.has_org_role(organization_id, ARRAY['supervisor', 'org_admin', 'platform_admin'])
  OR EXISTS (
    SELECT 1 FROM public.task_assignments ta
    WHERE ta.task_instance_id = task_instance_id AND ta.assignee_id = auth.uid() AND ta.is_active = true
  )
);

-- Audit Events: read-only for supervisors/admins/reviewers; zero client update/delete
CREATE POLICY audit_events_read ON public.audit_events FOR SELECT USING (
  public.has_org_role(organization_id, ARRAY['supervisor', 'org_admin', 'platform_admin', 'reviewer'])
);

-- Notifications: recipient only
CREATE POLICY notifications_recipient_rw ON public.notifications FOR ALL USING (recipient_id = auth.uid());

-- Evaluation tables: eval_engineer, supervisor, org_admin, platform_admin
CREATE POLICY eval_datasets_read ON public.evaluation_datasets FOR SELECT USING (
  public.has_org_role(organization_id, ARRAY['eval_engineer', 'supervisor', 'org_admin', 'platform_admin'])
);
CREATE POLICY eval_runs_rw ON public.evaluation_runs FOR ALL USING (
  public.has_org_role(organization_id, ARRAY['eval_engineer', 'org_admin', 'platform_admin'])
);

-- Private Storage Buckets (signed URLs only)
INSERT INTO storage.buckets (id, name, public)
VALUES
  ('karma-evidence-photos', 'karma-evidence-photos', false),
  ('karma-evidence-audio', 'karma-evidence-audio', false),
  ('karma-evidence-docs', 'karma-evidence-docs', false),
  ('karma-evidence-processed', 'karma-evidence-processed', false),
  ('karma-dossiers', 'karma-dossiers', false),
  ('karma-eval-datasets', 'karma-eval-datasets', false)
ON CONFLICT (id) DO NOTHING;
