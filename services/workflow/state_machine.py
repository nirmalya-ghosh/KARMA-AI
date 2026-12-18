from __future__ import annotations

from dataclasses import dataclass

TASK_LIFECYCLE_STATES: tuple[str, ...] = (
    "CREATED",
    "ASSIGNED",
    "IN_PROGRESS",
    "AWAITING_EVIDENCE",
    "AWAITING_CLARIFICATION",
    "VALIDATING",
    "DOCUMENTATION_COMPLETE",
    "READY_FOR_REVIEW",
    "SUBMITTED",
    "UNDER_REVIEW",
    "CLARIFICATION_REQUESTED",
    "RESUBMITTED",
    "REVIEW_RECORDED",
    "ARCHIVED",
)

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "CREATED": {"ASSIGNED", "ARCHIVED"},
    "ASSIGNED": {"IN_PROGRESS", "ARCHIVED"},
    "IN_PROGRESS": {"AWAITING_EVIDENCE", "AWAITING_CLARIFICATION", "VALIDATING", "READY_FOR_REVIEW"},
    "AWAITING_EVIDENCE": {"IN_PROGRESS", "VALIDATING", "AWAITING_CLARIFICATION"},
    "AWAITING_CLARIFICATION": {"IN_PROGRESS", "VALIDATING", "AWAITING_EVIDENCE"},
    "VALIDATING": {
        "AWAITING_EVIDENCE",
        "AWAITING_CLARIFICATION",
        "DOCUMENTATION_COMPLETE",
        "READY_FOR_REVIEW",
    },
    "DOCUMENTATION_COMPLETE": {"READY_FOR_REVIEW", "IN_PROGRESS", "VALIDATING"},
    "READY_FOR_REVIEW": {"SUBMITTED", "IN_PROGRESS", "VALIDATING"},
    "SUBMITTED": {"UNDER_REVIEW"},
    "UNDER_REVIEW": {"CLARIFICATION_REQUESTED", "REVIEW_RECORDED"},
    "CLARIFICATION_REQUESTED": {"RESUBMITTED", "IN_PROGRESS"},
    "RESUBMITTED": {"UNDER_REVIEW"},
    "REVIEW_RECORDED": {"ARCHIVED"},
    "ARCHIVED": set(),
}


class InvalidStateTransitionError(ValueError):
    def __init__(self, current_state: str, target_state: str) -> None:
        super().__init__(f"Invalid workflow transition: {current_state} -> {target_state}")
        self.current_state = current_state
        self.target_state = target_state


def assert_transition(current_state: str, target_state: str) -> str:
    if current_state == target_state:
        return target_state
    allowed = ALLOWED_TRANSITIONS.get(current_state)
    if allowed is None or target_state not in allowed:
        raise InvalidStateTransitionError(current_state, target_state)
    return target_state


def determine_post_validation_state(
    *,
    missing_count: int,
    blocking_contradiction_count: int,
    unreadable_evidence_count: int,
    failed_rule_count: int,
    has_escalation: bool,
    allow_submit_with_disclosure: bool = True,
) -> str:
    if blocking_contradiction_count > 0:
        return "AWAITING_CLARIFICATION"
    if unreadable_evidence_count > 0 or missing_count > 0:
        return "READY_FOR_REVIEW" if (has_escalation and allow_submit_with_disclosure) else "AWAITING_EVIDENCE"
    if failed_rule_count > 0:
        return "READY_FOR_REVIEW" if allow_submit_with_disclosure else "AWAITING_CLARIFICATION"
    return "DOCUMENTATION_COMPLETE"


@dataclass
class PlannedQuestion:
    priority: int
    issue_type: str
    step_key: str | None
    field_key: str | None
    prompt: str
    why_it_matters: str


def plan_next_question(
    *,
    protocol: dict,
    observations: list[dict],
    contradictions: list[dict],
    evidence_items: list[dict],
    escalations: list[dict],
    language: str = "en",
) -> PlannedQuestion | None:
    """Deterministic Adaptive Question Planner prioritizing highest-risk documentation gaps."""
    open_escalations = [e for e in escalations if e.get("status") == "open"]
    if open_escalations:
        return PlannedQuestion(
            priority=1,
            issue_type="authority_escalation",
            step_key=None,
            field_key=None,
            prompt=_localize(
                language,
                en="An authority-boundary escalation is active and queued for a qualified reviewer. Please confirm any remaining factual observations or submit the dossier.",
                hi="एक विशेषज्ञ समीक्षा (escalation) सक्रिय है। कृपया शेष तथ्यात्मक जानकारी की पुष्टि करें या डॉसियर सबमिट करें।",
                bn="একটি বিশেষজ্ঞ পর্যালোচনা (escalation) সক্রিয় আছে। বাকি তথ্য নিশ্চিত করুন অথবা ডসিয়ার জমা দিন।",
                or_text="ଏକ ବିଶେଷଜ୍ଞ ସମୀକ୍ଷା (escalation) ସକ୍ରିୟ ଅଛି। ଦୟାକରି ବାକି ତଥ୍ୟ ନିଶ୍ଚିତ କରନ୍ତୁ କିମ୍ବା ଡସିଅର୍ ଦାଖଲ କରନ୍ତୁ।",
            ),
            why_it_matters="Professional/safety conclusions require a qualified human reviewer.",
        )

    rejected_ev = [ev for ev in evidence_items if ev.get("processing_status") == "quality_rejected"]
    if rejected_ev:
        first = rejected_ev[0]
        return PlannedQuestion(
            priority=2,
            issue_type="unreadable_evidence",
            step_key=first.get("step_key"),
            field_key=None,
            prompt=_localize(
                language,
                en="The previous photograph or document was unreadable (blurry or too dark). Please capture a clearer image.",
                hi="पिछली फोटो या दस्तावेज़ स्पष्ट नहीं था। कृपया एक साफ फोटो दोबारा लें।",
                bn="আগের ছবি বা নথি স্পষ্ট ছিল না। অনুগ্রহ করে আরও পরিষ্কার ছবি তুলুন।",
                or_text="ପୂର୍ବ ଫଟୋ କିମ୍ବା ଡକ୍ୟୁମେଣ୍ଟ୍ ସ୍ପଷ୍ଟ ନଥିଲା। ଦୟାକରି ଆଉ ଏକ ସ୍ପଷ୍ଟ ଫଟୋ ନିଅନ୍ତୁ।",
            ),
            why_it_matters="Unreadable evidence cannot ground extracted fields.",
        )

    open_contradictions = [c for c in contradictions if c.get("status") in ("open", "awaiting_clarification")]
    if open_contradictions:
        c = open_contradictions[0]
        return PlannedQuestion(
            priority=3,
            issue_type="contradiction",
            step_key=None,
            field_key=c.get("field_key"),
            prompt=f"Contradiction detected on '{c.get('field_key')}': {c.get('description')} Please confirm the accurate value or upload replacement evidence.",
            why_it_matters="Conflicting evidence across sources cannot be silently resolved.",
        )

    active_by_field = {
        o["field_key"]: o
        for o in observations
        if o.get("extraction_status") in ("confirmed", "candidate")
    }

    unconfirmed = [
        o for o in observations
        if o.get("extraction_status") == "candidate" and o.get("requires_confirmation")
    ]
    if unconfirmed:
        obs = unconfirmed[0]
        return PlannedQuestion(
            priority=4,
            issue_type="confirmation_required",
            step_key=None,
            field_key=obs["field_key"],
            prompt=f"Please confirm '{obs['field_key']}': recorded value is {obs.get('normalized_value')} {obs.get('unit') or ''}".strip(),
            why_it_matters="Protocol requires explicit confirmation of units/values.",
        )

    steps = sorted(protocol.get("steps", []), key=lambda s: s.get("step_order", 0))
    for step in steps:
        for field in step.get("fields", []):
            if field.get("required") and field["id"] not in active_by_field:
                return PlannedQuestion(
                    priority=5,
                    issue_type="missing_field",
                    step_key=step["id"],
                    field_key=field["id"],
                    prompt=_localize_step_prompt(language, step, field),
                    why_it_matters=f"Mandatory field '{field['label']}' for step '{step['title']}'.",
                )
        for ev_req in step.get("evidence_requirements", []):
            req_type = ev_req["media_type"]
            min_count = ev_req.get("min_count", 1)
            matching = [
                e for e in evidence_items
                if e.get("step_key") == step["id"]
                and e.get("processing_status") != "quality_rejected"
                and _matches_media_type(e.get("source_type", ""), req_type)
            ]
            if len(matching) < min_count:
                return PlannedQuestion(
                    priority=6,
                    issue_type="missing_evidence",
                    step_key=step["id"],
                    field_key=None,
                    prompt=f"Step '{step['title']}': please provide {ev_req.get('description') or req_type} ({len(matching)}/{min_count} captured).",
                    why_it_matters="Required supporting evidence is missing for this checklist step.",
                )

    return None


def _matches_media_type(source_type: str, media_type: str) -> bool:
    mapping = {
        "image": {"camera", "image_upload"},
        "audio": {"audio_note"},
        "document": {"document_upload", "form"},
    }
    return source_type in mapping.get(media_type, set())


def _localize(language: str, *, en: str, hi: str, bn: str, or_text: str) -> str:
    return {"hi": hi, "bn": bn, "or": or_text}.get(language, en)


def _localize_step_prompt(language: str, step: dict, field: dict) -> str:
    if language == "hi":
        return f"चरण '{step['title']}': कृपया '{field['label']}' दर्ज करें या बोलें। {step.get('guidance', '')}"
    if language == "bn":
        return f"ধাপ '{step['title']}': অনুগ্রহ করে '{field['label']}' বলুন বা লিখুন। {step.get('guidance', '')}"
    if language == "or":
        return f"ସୋପାନ '{step['title']}': ଦୟାକରି '{field['label']}' କୁହନ୍ତୁ କିମ୍ବା ଲେଖନ୍ତୁ। {step.get('guidance', '')}"
    return f"Step '{step['title']}': Please provide '{field['label']}'. {step.get('guidance', '')}".strip()
