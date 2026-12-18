from __future__ import annotations

import asyncio
import json
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any

import jwt
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from api.store import DEMO_USERS, store
from common import (
    AuthenticatedUser,
    Role,
    sanitize_untrusted_text,
    settings,
    sha256_bytes,
    utc_now_iso,
)
from evaluation.labs import run_evaluation_suite
from evidence.pipeline import (
    build_evidence_knowledge_graph,
    extract_from_image_or_doc,
    validate_upload_magic_bytes,
)
from reporting.dossier import build_dossier_payload, export_dossier_csv, render_dossier_pdf
from speech.pipeline import (
    analyze_wav_audio,
    extract_candidate_fields_from_text,
    parse_allowlisted_command,
    repair_spoken_transcript,
    transcribe_audio_with_adapter,
)
from validation.normalizer import normalize_field_value, normalize_unit
from validation.rules import detect_contradictions, evaluate_protocol_rules
from workflow.protocol_and_authority import check_authority_boundary, validate_protocol_definition
from workflow.state_machine import (
    assert_transition,
    determine_post_validation_state,
    plan_next_question,
)

# In-memory SSE event subscribers keyed by conversation_id
_CONV_SUBSCRIBERS: dict[str, list[asyncio.Queue[dict[str, Any]]]] = {}


async def _emit_event(conversation_id: str, event_type: str, data: dict[str, Any]) -> None:
    payload = {"type": event_type, "timestamp": utc_now_iso(), "data": data}
    for queue in _CONV_SUBSCRIBERS.get(conversation_id, []):
        await queue.put(payload)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await store.init()
    yield


app = FastAPI(
    title="KARMA AI API",
    version="1.0.0",
    description="Knowledge-Assisted Reality and Multimodal Assessment — EY Techathon 7.0 Challenge II",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def correlation_and_security_headers(request: Request, call_next):
    corr_id = request.headers.get("X-Correlation-ID") or f"req_{uuid.uuid4().hex[:12]}"
    request.state.correlation_id = corr_id
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = corr_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


def api_error(status_code: int, code: str, message: str, correlation_id: str = "", details: dict[str, Any] | None = None) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"error": {"code": code, "message": message, "correlation_id": correlation_id, "details": details or {}}},
    )


def _issue_local_jwt(user_info: dict[str, str], email: str) -> str:
    now = int(time.time())
    payload = {
        "sub": user_info["user_id"],
        "email": email,
        "full_name": user_info["full_name"],
        "organization_id": user_info["organization_id"],
        "role": user_info["role"],
        "preferred_language": user_info.get("preferred_language", "en"),
        "iat": now,
        "exp": now + 86400,
    }
    return jwt.encode(payload, settings.local_auth_secret, algorithm="HS256")


def get_current_user(request: Request, authorization: str | None = Header(default=None)) -> AuthenticatedUser:
    corr_id = getattr(request.state, "correlation_id", "")
    if not authorization or not authorization.startswith("Bearer "):
        raise api_error(401, "UNAUTHORIZED", "Missing Bearer authentication token", corr_id)
    token = authorization.split(" ", 1)[1].strip()
    secrets_to_try = [s for s in [settings.local_auth_secret, settings.supabase_jwt_secret] if s]
    decoded: dict[str, Any] | None = None
    for secret in secrets_to_try:
        try:
            decoded = jwt.decode(token, secret, algorithms=["HS256"], options={"verify_aud": False})
            break
        except jwt.PyJWTError:
            continue
    if not decoded:
        raise api_error(401, "INVALID_TOKEN", "Invalid or expired authentication token", corr_id)

    role_raw = decoded.get("role") or decoded.get("app_metadata", {}).get("role") or "worker"
    try:
        role = Role(role_raw)
    except ValueError as exc:
        raise api_error(403, "INVALID_ROLE", "Unrecognized user role", corr_id) from exc

    return AuthenticatedUser(
        user_id=str(decoded["sub"]),
        email=str(decoded.get("email", "")),
        full_name=str(decoded.get("full_name", "KARMA User")),
        organization_id=str(decoded.get("organization_id", "00000000-0000-4000-8000-000000000001")),
        role=role,
        preferred_language=str(decoded.get("preferred_language", "en")),
    )


def require_roles(*allowed: Role):
    def _dep(request: Request, user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role not in allowed:
            raise api_error(
                403,
                "FORBIDDEN",
                f"Role '{user.role.value}' is not permitted for this operation.",
                getattr(request.state, "correlation_id", ""),
            )
        return user
    return _dep


# --- Request Models ---

class DemoLoginRequest(BaseModel):
    email: str


class CreateTaskRequest(BaseModel):
    protocol_version_id: str
    task_code: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=3, max_length=200)
    description: str = ""
    assigned_worker_id: str
    assigned_reviewer_id: str | None = None


class MessageTurnRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    language: str = "en"
    step_key: str | None = None


class ObservationCreateRequest(BaseModel):
    field_key: str
    raw_value: str
    unit: str | None = None
    source_evidence_ids: list[str] = Field(min_length=1)
    observation_origin: str = "worker_reported"


class ObservationCorrectRequest(BaseModel):
    raw_value: str
    unit: str | None = None
    rationale: str = Field(min_length=3)
    source_evidence_ids: list[str] = Field(min_length=1)


class ClarificationResponseRequest(BaseModel):
    response_text: str = Field(min_length=1)
    corrected_field_key: str | None = None
    corrected_value: str | None = None
    corrected_unit: str | None = None
    replacement_evidence_id: str | None = None


class ReviewOutcomeRequest(BaseModel):
    outcome: str = Field(pattern="^(documentation_accepted|clarification_requested|escalated_specialist|rejected_incomplete)$")
    human_rationale: str = Field(min_length=3)


class ReviewCommentRequest(BaseModel):
    target_type: str = Field(pattern="^(dossier|field|evidence|contradiction)$")
    target_id: str | None = None
    comment_text: str = Field(min_length=1)


class CreateProtocolRequest(BaseModel):
    definition: dict[str, Any]


class EvalRunRequest(BaseModel):
    system_variant: str = "karma_full"
    split_filter: str | None = None


# --- Helpers ---

async def _get_task_and_protocol(task_id: str, user: AuthenticatedUser, corr_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    task = await store.get_record("task_instances", task_id, user.organization_id)
    if not task:
        raise api_error(404, "TASK_NOT_FOUND", "Task not found or outside your organization scope", corr_id)
    if user.role == Role.WORKER and task.get("assigned_worker_id") != user.user_id:
        raise api_error(403, "TASK_NOT_ASSIGNED", "Workers may only access tasks assigned to them", corr_id)
    pv = await store.get_record("protocol_versions", task["protocol_version_id"], user.organization_id)
    if not pv:
        raise api_error(500, "PROTOCOL_MISSING", "Pinned protocol version could not be loaded", corr_id)
    return task, pv["definition"]


async def _run_task_validation_pipeline(
    *,
    task: dict[str, Any],
    protocol: dict[str, Any],
    user: AuthenticatedUser,
    corr_id: str,
) -> dict[str, Any]:
    org_id = user.organization_id
    observations = await store.list_records("extracted_observations", org_id, {"task_instance_id": task["id"]})
    evidence_items = await store.list_records("evidence_items", org_id, {"task_instance_id": task["id"]})
    ev_by_id = {e["id"]: e for e in evidence_items}

    # Detect contradictions and reconcile open contradictions table
    detected = detect_contradictions(protocol=protocol, observations=observations, evidence_by_id=ev_by_id)
    existing_conflicts = await store.list_records("contradictions", org_id, {"task_instance_id": task["id"]})
    existing_open_by_field = {c["field_key"]: c for c in existing_conflicts if c["status"] in ("open", "awaiting_clarification")}

    for d in detected:
        if d["field_key"] not in existing_open_by_field:
            cid = str(uuid.uuid4())
            rec = await store.upsert_record("contradictions", cid, org_id, {**d, "task_instance_id": task["id"]})
            existing_conflicts.append(rec)
            # Create clarification request automatically
            await store.upsert_record(
                "clarification_requests",
                str(uuid.uuid4()),
                org_id,
                {
                    "task_instance_id": task["id"],
                    "issue_type": "contradiction",
                    "field_key": d["field_key"],
                    "contradiction_id": cid,
                    "question_text": f"Conflicting values detected for {d['field_key']}. Please clarify the correct observation.",
                    "why_it_matters": d["description"],
                    "status": "open",
                    "requested_by": user.user_id,
                },
            )
            await store.append_audit(
                organization_id=org_id,
                actor_id=user.user_id,
                actor_type="system",
                entity_type="contradiction",
                entity_id=cid,
                action="contradiction.detected",
                correlation_id=corr_id,
                payload={"task_id": task["id"], "field_key": d["field_key"], "severity": d["severity"]},
            )

    # Mark resolved if detected list no longer shows conflict on a field
    detected_fields = {d["field_key"] for d in detected}
    for ec in existing_conflicts:
        if ec["status"] in ("open", "awaiting_clarification") and ec["field_key"] not in detected_fields:
            ec["status"] = "resolved"
            ec["resolved_at"] = utc_now_iso()
            ec["resolution_rationale"] = "Consistent observations recorded after clarification."
            await store.upsert_record("contradictions", ec["id"], org_id, ec)

    val_results, readiness = evaluate_protocol_rules(
        protocol=protocol,
        observations=observations,
        evidence_items=evidence_items,
        contradictions=existing_conflicts,
    )

    run_id = str(uuid.uuid4())
    await store.upsert_record(
        "validation_runs",
        run_id,
        org_id,
        {
            "task_instance_id": task["id"],
            "protocol_version_id": task["protocol_version_id"],
            "triggered_by": user.user_id,
            "readiness_metrics": readiness,
            "results": val_results,
        },
    )
    await store.append_audit(
        organization_id=org_id,
        actor_id=user.user_id,
        actor_type="system",
        entity_type="validation_run",
        entity_id=run_id,
        action="validation.executed",
        correlation_id=corr_id,
        payload={"task_id": task["id"], "readiness": readiness},
    )
    return {"run_id": run_id, "results": val_results, "readiness": readiness, "contradictions": existing_conflicts}


# --- System & Health ---

@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "service": "karma-api", "timestamp": utc_now_iso()}


@app.get("/api/v1/ready")
async def ready():
    await store.init()
    return {"status": "ready", "database": "sqlite_local", "storage": "local_private", "timestamp": utc_now_iso()}


@app.get("/api/v1/system/status")
async def system_status():
    return {
        "status": "operational",
        "environment": settings.karma_env,
        "competition_lock": settings.karma_competition_lock,
        "active_protocol_id": settings.karma_active_protocol_id,
        "active_protocol_version": settings.karma_active_protocol_version,
    }


@app.get("/api/v1/system/providers")
async def system_providers():
    return {
        "providers": [
            {"name": "gemini", "capability": "multimodal_vision", "configured": bool(settings.gemini_api_key), "model": settings.gemini_model},
            {"name": "sarvam", "capability": "indian_asr", "configured": bool(settings.sarvam_api_key), "model": "saarika:v2"},
            {"name": "openai_whisper", "capability": "asr", "configured": bool(settings.openai_api_key), "model": settings.whisper_model},
            {"name": "deterministic_local", "capability": "validation_quality_ocr", "configured": True, "model": "karma-deterministic-v1"},
        ]
    }


# --- Auth ---

@app.post("/api/v1/auth/demo-session")
async def create_demo_session(body: DemoLoginRequest, request: Request):
    corr_id = getattr(request.state, "correlation_id", "")
    user_info = DEMO_USERS.get(body.email.strip().lower())
    if not user_info:
        raise api_error(404, "DEMO_USER_NOT_FOUND", "Unknown demo email address", corr_id)
    token = _issue_local_jwt(user_info, body.email.strip().lower())
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {**user_info, "email": body.email.strip().lower()},
    }


@app.get("/api/v1/auth/me")
async def auth_me(user: AuthenticatedUser = Depends(get_current_user)):
    return {
        "user_id": user.user_id,
        "email": user.email,
        "full_name": user.full_name,
        "organization_id": user.organization_id,
        "role": user.role.value,
        "preferred_language": user.preferred_language,
    }


# --- Tasks ---

@app.get("/api/v1/tasks")
async def list_tasks(user: AuthenticatedUser = Depends(get_current_user)):
    tasks = await store.list_records("task_instances", user.organization_id)
    if user.role == Role.WORKER:
        tasks = [t for t in tasks if t.get("assigned_worker_id") == user.user_id]
    return {"tasks": tasks}


@app.post("/api/v1/tasks", status_code=201)
async def create_task(
    body: CreateTaskRequest,
    request: Request,
    user: AuthenticatedUser = Depends(require_roles(Role.SUPERVISOR, Role.ORG_ADMIN, Role.PLATFORM_ADMIN)),
):
    corr_id = getattr(request.state, "correlation_id", "")
    pv = await store.get_record("protocol_versions", body.protocol_version_id, user.organization_id)
    if not pv or pv.get("status") != "published":
        raise api_error(400, "INVALID_PROTOCOL_VERSION", "Task must be pinned to a published protocol version", corr_id)

    task_id = str(uuid.uuid4())
    first_step = pv["definition"]["steps"][0]["id"]
    task = await store.upsert_record(
        "task_instances",
        task_id,
        user.organization_id,
        {
            "protocol_version_id": body.protocol_version_id,
            "task_code": body.task_code,
            "title": body.title,
            "description": body.description,
            "lifecycle_state": "ASSIGNED",
            "current_step_key": first_step,
            "assigned_worker_id": body.assigned_worker_id,
            "assigned_reviewer_id": body.assigned_reviewer_id,
            "version": 1,
        },
    )
    await store.append_audit(
        organization_id=user.organization_id,
        actor_id=user.user_id,
        actor_type="user",
        entity_type="task_instance",
        entity_id=task_id,
        action="task.created",
        correlation_id=corr_id,
        payload={"task_code": body.task_code, "protocol_version_id": body.protocol_version_id},
    )
    return {"task": task}


@app.get("/api/v1/tasks/{task_id}")
async def get_task(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    return {"task": task, "protocol": protocol}


@app.post("/api/v1/tasks/{task_id}/start")
async def start_task(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    new_state = assert_transition(task["lifecycle_state"], "IN_PROGRESS")
    task["lifecycle_state"] = new_state
    task["version"] = task.get("version", 1) + 1
    await store.upsert_record("task_instances", task_id, user.organization_id, task)
    await store.append_audit(
        organization_id=user.organization_id,
        actor_id=user.user_id,
        actor_type="user",
        entity_type="task_instance",
        entity_id=task_id,
        action="task.started",
        correlation_id=corr_id,
        payload={"state": new_state},
    )
    return {"task": task, "protocol": protocol}


@app.post("/api/v1/tasks/{task_id}/pause")
async def pause_task(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, _ = await _get_task_and_protocol(task_id, user, corr_id)
    task["paused_at"] = utc_now_iso()
    await store.upsert_record("task_instances", task_id, user.organization_id, task)
    return {"task": task}


@app.post("/api/v1/tasks/{task_id}/resume")
async def resume_task(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    task["paused_at"] = None
    await store.upsert_record("task_instances", task_id, user.organization_id, task)
    obs = await store.list_records("extracted_observations", user.organization_id, {"task_instance_id": task_id})
    ev = await store.list_records("evidence_items", user.organization_id, {"task_instance_id": task_id})
    conflicts = await store.list_records("contradictions", user.organization_id, {"task_instance_id": task_id})
    escs = await store.list_records("escalations", user.organization_id, {"task_instance_id": task_id})
    next_q = plan_next_question(protocol=protocol, observations=obs, contradictions=conflicts, evidence_items=ev, escalations=escs, language=user.preferred_language)
    return {"task": task, "next_question": next_q.__dict__ if next_q else None}


@app.get("/api/v1/tasks/{task_id}/state")
async def get_task_state(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    org_id = user.organization_id
    obs = await store.list_records("extracted_observations", org_id, {"task_instance_id": task_id})
    ev = await store.list_records("evidence_items", org_id, {"task_instance_id": task_id})
    conflicts = await store.list_records("contradictions", org_id, {"task_instance_id": task_id})
    clarifications = await store.list_records("clarification_requests", org_id, {"task_instance_id": task_id})
    escs = await store.list_records("escalations", org_id, {"task_instance_id": task_id})
    val_runs = await store.list_records("validation_runs", org_id, {"task_instance_id": task_id})
    latest_val = val_runs[-1] if val_runs else {"results": [], "readiness_metrics": {}}
    next_q = plan_next_question(protocol=protocol, observations=obs, contradictions=conflicts, evidence_items=ev, escalations=escs, language=user.preferred_language)
    return {
        "task": task,
        "protocol": protocol,
        "observations": obs,
        "evidence_items": ev,
        "contradictions": conflicts,
        "clarifications": clarifications,
        "escalations": escs,
        "validation": latest_val,
        "next_question": next_q.__dict__ if next_q else None,
    }


@app.get("/api/v1/tasks/{task_id}/checklist")
async def get_task_checklist(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    _, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    obs = await store.list_records("extracted_observations", user.organization_id, {"task_instance_id": task_id})
    ev = await store.list_records("evidence_items", user.organization_id, {"task_instance_id": task_id})
    active_obs = [o for o in obs if o.get("extraction_status") in ("confirmed", "candidate")]

    checklist = []
    for step in sorted(protocol.get("steps", []), key=lambda s: s.get("step_order", 0)):
        step_fields = {f["id"] for f in step.get("fields", [])}
        captured = [o for o in active_obs if o["field_key"] in step_fields]
        step_ev = [e for e in ev if e.get("step_key") == step["id"]]
        req_count = sum(1 for f in step.get("fields", []) if f.get("required"))
        status = "completed" if len({o["field_key"] for o in captured}) >= req_count and req_count > 0 else "pending"
        if any(e.get("processing_status") == "quality_rejected" for e in step_ev):
            status = "needs_clarification"
        checklist.append({
            **step,
            "status": status,
            "captured_observations": captured,
            "evidence_items": step_ev,
        })
    return {"steps": checklist}


@app.post("/api/v1/tasks/{task_id}/submit")
async def submit_task(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    val_summary = await _run_task_validation_pipeline(task=task, protocol=protocol, user=user, corr_id=corr_id)
    blocking = [c for c in val_summary["contradictions"] if c["status"] in ("open", "awaiting_clarification") and c["severity"] == "blocking"]
    if blocking:
        raise api_error(409, "BLOCKING_CONTRADICTIONS", "Resolve blocking contradictions before submitting dossier for review.", corr_id, {"contradictions": blocking})

    if task["lifecycle_state"] in ("IN_PROGRESS", "AWAITING_EVIDENCE", "AWAITING_CLARIFICATION", "VALIDATING", "DOCUMENTATION_COMPLETE"):
        task["lifecycle_state"] = "READY_FOR_REVIEW"
    target = "RESUBMITTED" if task["lifecycle_state"] == "CLARIFICATION_REQUESTED" else "SUBMITTED"
    task["lifecycle_state"] = assert_transition(task["lifecycle_state"], target)
    await store.upsert_record("task_instances", task_id, user.organization_id, task)
    await store.append_audit(
        organization_id=user.organization_id,
        actor_id=user.user_id,
        actor_type="user",
        entity_type="task_instance",
        entity_id=task_id,
        action="task.submitted",
        correlation_id=corr_id,
        payload={"lifecycle_state": task["lifecycle_state"]},
    )
    return {"task": task, "validation": val_summary}


# --- Conversations & Speech ---

@app.post("/api/v1/tasks/{task_id}/conversations")
async def create_or_get_conversation(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    existing = await store.list_records("conversations", user.organization_id, {"task_instance_id": task_id})
    if existing:
        conv = existing[0]
    else:
        cid = str(uuid.uuid4())
        conv = await store.upsert_record(
            "conversations",
            cid,
            user.organization_id,
            {
                "task_instance_id": task_id,
                "worker_id": user.user_id,
                "active_language": user.preferred_language,
            },
        )
        # Initial greeting message
        await store.upsert_record(
            "conversation_messages",
            str(uuid.uuid4()),
            user.organization_id,
            {
                "conversation_id": cid,
                "sender_role": "assistant",
                "raw_text": f"Started guided workflow for '{protocol['title']}'. Step 1: {protocol['steps'][0]['guidance']}",
                "detected_language": user.preferred_language,
                "step_key": protocol["steps"][0]["id"],
            },
        )
    msgs = await store.list_records("conversation_messages", user.organization_id, {"conversation_id": conv["id"]})
    return {"conversation": conv, "messages": msgs}


@app.get("/api/v1/conversations/{conv_id}")
async def get_conversation(conv_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    conv = await store.get_record("conversations", conv_id, user.organization_id)
    if not conv:
        raise api_error(404, "CONVERSATION_NOT_FOUND", "Conversation not found", corr_id)
    msgs = await store.list_records("conversation_messages", user.organization_id, {"conversation_id": conv_id})
    return {"conversation": conv, "messages": msgs}


async def _process_worker_utterance(
    *,
    conv: dict[str, Any],
    task: dict[str, Any],
    protocol: dict[str, Any],
    raw_text: str,
    evidence_id: str,
    language: str,
    user: AuthenticatedUser,
    corr_id: str,
) -> dict[str, Any]:
    cleaned_text, injection_flags = sanitize_untrusted_text(raw_text)
    repair = repair_spoken_transcript(cleaned_text)
    repaired_text = repair["repaired_transcript"]
    detected_lang = repair["detected_language"]

    # Record worker message
    worker_msg = await store.upsert_record(
        "conversation_messages",
        str(uuid.uuid4()),
        user.organization_id,
        {
            "conversation_id": conv["id"],
            "sender_role": "worker",
            "raw_text": raw_text,
            "repaired_text": repaired_text,
            "detected_language": detected_lang,
            "metadata": {"self_corrections": repair["self_corrections"], "security_flags": injection_flags},
        },
    )

    # 1. Authority boundary check FIRST
    auth_violation = check_authority_boundary(repaired_text, protocol)
    if auth_violation:
        esc_id = str(uuid.uuid4())
        esc = await store.upsert_record(
            "escalations",
            esc_id,
            user.organization_id,
            {
                "task_instance_id": task["id"],
                "trigger_type": "authority_boundary",
                "reason": auth_violation["category"],
                "escalation_package": auth_violation,
                "status": "open",
                "escalated_by": user.user_id,
            },
        )
        await store.append_audit(
            organization_id=user.organization_id,
            actor_id=user.user_id,
            actor_type="system",
            entity_type="escalation",
            entity_id=esc_id,
            action="authority_boundary.triggered",
            correlation_id=corr_id,
            payload={"task_id": task["id"], "category": auth_violation["category"]},
        )
        assistant_msg = await store.upsert_record(
            "conversation_messages",
            str(uuid.uuid4()),
            user.organization_id,
            {
                "conversation_id": conv["id"],
                "sender_role": "assistant",
                "raw_text": auth_violation["refusal_message"],
                "detected_language": language,
                "metadata": {"escalation_id": esc_id},
            },
        )
        return {"worker_message": worker_msg, "assistant_message": assistant_msg, "escalation": esc, "extracted": []}

    # 2. Allowlisted voice commands
    cmd = parse_allowlisted_command(repaired_text)
    if cmd and "language" in cmd["params"]:
        conv["active_language"] = cmd["params"]["language"]
        await store.upsert_record("conversations", conv["id"], user.organization_id, conv)

    # 3. Extract candidate fields strictly grounded to evidence_id
    candidates = extract_candidate_fields_from_text(text=repaired_text, protocol=protocol, evidence_id=evidence_id)
    created_obs: list[dict[str, Any]] = []
    for cand in candidates:
        obs_id = str(uuid.uuid4())
        obs_rec = await store.upsert_record(
            "extracted_observations",
            obs_id,
            user.organization_id,
            {
                "task_instance_id": task["id"],
                "field_key": cand["field_id"],
                "raw_value": cand["raw_value"],
                "normalized_value": cand["normalized_value"],
                "unit": cand.get("unit"),
                "observation_origin": "worker_reported",
                "extraction_status": "candidate" if cand.get("requires_confirmation") else "confirmed",
                "confidence": cand.get("confidence"),
                "confidence_method": cand.get("confidence_method", "unavailable"),
                "requires_confirmation": cand.get("requires_confirmation", False),
                "source_evidence_ids": cand["source_evidence_ids"],
                "source_location": cand.get("source_location", {}),
                "limitations": cand.get("limitations", []),
                "created_by": user.user_id,
            },
        )
        created_obs.append(obs_rec)
        await _emit_event(conv["id"], "observation.extracted", obs_rec)

    # 4. Run validation & Adaptive Question Planner
    if task["lifecycle_state"] == "ASSIGNED":
        task["lifecycle_state"] = "IN_PROGRESS"
        await store.upsert_record("task_instances", task["id"], user.organization_id, task)

    val_summary = await _run_task_validation_pipeline(task=task, protocol=protocol, user=user, corr_id=corr_id)
    all_obs = await store.list_records("extracted_observations", user.organization_id, {"task_instance_id": task["id"]})
    all_ev = await store.list_records("evidence_items", user.organization_id, {"task_instance_id": task["id"]})
    all_escs = await store.list_records("escalations", user.organization_id, {"task_instance_id": task["id"]})

    next_q = plan_next_question(
        protocol=protocol,
        observations=all_obs,
        contradictions=val_summary["contradictions"],
        evidence_items=all_ev,
        escalations=all_escs,
        language=conv.get("active_language", language),
    )

    if cmd and cmd["command"] == "repeat":
        msgs = await store.list_records("conversation_messages", user.organization_id, {"conversation_id": conv["id"]})
        prev_assistant = [m for m in msgs if m["sender_role"] == "assistant"]
        reply_text = prev_assistant[-1]["raw_text"] if prev_assistant else (next_q.prompt if next_q else "All mandatory requirements are captured.")
    elif next_q:
        reply_text = next_q.prompt
    else:
        reply_text = "All mandatory fields and evidence requirements are captured and validated. You may preview and submit the dossier for expert review."

    assistant_msg = await store.upsert_record(
        "conversation_messages",
        str(uuid.uuid4()),
        user.organization_id,
        {
            "conversation_id": conv["id"],
            "sender_role": "assistant",
            "raw_text": reply_text,
            "detected_language": conv.get("active_language", language),
        },
    )
    await _emit_event(conv["id"], "validation.completed", val_summary["readiness"])
    return {
        "worker_message": worker_msg,
        "assistant_message": assistant_msg,
        "extracted": created_obs,
        "validation": val_summary,
        "next_question": next_q.__dict__ if next_q else None,
        "repair": repair,
    }


@app.post("/api/v1/conversations/{conv_id}/messages")
async def post_conversation_message(conv_id: str, body: MessageTurnRequest, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    conv = await store.get_record("conversations", conv_id, user.organization_id)
    if not conv:
        raise api_error(404, "CONVERSATION_NOT_FOUND", "Conversation not found", corr_id)
    task, protocol = await _get_task_and_protocol(conv["task_instance_id"], user, corr_id)

    # Create a text_note evidence record so every material observation links to an immutable evidence_id
    ev_id = str(uuid.uuid4())
    raw_bytes = body.text.encode("utf-8")
    rel_path = store.save_evidence_blob(user.organization_id, ev_id, "worker_note.txt", raw_bytes)
    await store.upsert_record(
        "evidence_items",
        ev_id,
        user.organization_id,
        {
            "task_instance_id": task["id"],
            "step_key": body.step_key or task.get("current_step_key"),
            "uploader_id": user.user_id,
            "source_type": "text_note",
            "mime_type": "text/plain",
            "file_size_bytes": len(raw_bytes),
            "storage_path": rel_path,
            "content_hash": sha256_bytes(raw_bytes),
            "processing_status": "completed",
            "quality_indicators": {"readable": True},
            "captured_at": utc_now_iso(),
        },
    )
    return await _process_worker_utterance(
        conv=conv,
        task=task,
        protocol=protocol,
        raw_text=body.text,
        evidence_id=ev_id,
        language=body.language,
        user=user,
        corr_id=corr_id,
    )


@app.post("/api/v1/conversations/{conv_id}/audio")
async def post_conversation_audio(
    conv_id: str,
    request: Request,
    file: UploadFile = File(...),
    language_hint: str = Form("en"),
    fallback_transcript: str | None = Form(None),
    step_key: str | None = Form(None),
    user: AuthenticatedUser = Depends(get_current_user),
):
    corr_id = getattr(request.state, "correlation_id", "")
    conv = await store.get_record("conversations", conv_id, user.organization_id)
    if not conv:
        raise api_error(404, "CONVERSATION_NOT_FOUND", "Conversation not found", corr_id)
    task, protocol = await _get_task_and_protocol(conv["task_instance_id"], user, corr_id)

    audio_bytes = await file.read()
    if len(audio_bytes) > settings.max_upload_bytes:
        raise api_error(413, "PAYLOAD_TOO_LARGE", "Audio file exceeds upload limit", corr_id)

    quality = analyze_wav_audio(audio_bytes)
    ev_id = str(uuid.uuid4())
    rel_path = store.save_evidence_blob(user.organization_id, ev_id, file.filename or "audio.wav", audio_bytes)
    ev_rec = await store.upsert_record(
        "evidence_items",
        ev_id,
        user.organization_id,
        {
            "task_instance_id": task["id"],
            "step_key": step_key or task.get("current_step_key"),
            "uploader_id": user.user_id,
            "source_type": "audio_note",
            "mime_type": file.content_type or "audio/wav",
            "file_size_bytes": len(audio_bytes),
            "storage_path": rel_path,
            "content_hash": sha256_bytes(audio_bytes),
            "processing_status": "completed" if quality["valid"] else "quality_rejected",
            "quality_indicators": quality,
            "captured_at": utc_now_iso(),
        },
    )

    asr = await transcribe_audio_with_adapter(
        audio_bytes=audio_bytes,
        filename=file.filename or "audio.wav",
        language_hint=language_hint,
        fallback_transcript=fallback_transcript,
    )
    await _emit_event(conv_id, "speech.transcription.completed", {"transcript": asr.transcript, "language": asr.detected_language, "provider": asr.provider})

    await store.upsert_record(
        "inference_events",
        str(uuid.uuid4()),
        user.organization_id,
        {
            "task_instance_id": task["id"],
            "provider_name": asr.provider,
            "model_name": asr.model,
            "capability": "asr",
            "latency_ms": asr.latency_ms,
            "audio_duration_ms": quality.get("duration_ms") or 0,
            "succeeded": bool(asr.transcript),
        },
    )

    if not asr.transcript:
        return {"evidence": ev_rec, "asr": asr.__dict__, "message": "Audio captured, but no transcript was produced. Please repeat clearly or type observation."}

    result = await _process_worker_utterance(
        conv=conv,
        task=task,
        protocol=protocol,
        raw_text=asr.transcript,
        evidence_id=ev_id,
        language=asr.detected_language,
        user=user,
        corr_id=corr_id,
    )
    return {**result, "evidence": ev_rec, "asr": asr.__dict__}


@app.get("/api/v1/conversations/{conv_id}/events")
async def stream_conversation_events(conv_id: str, user: AuthenticatedUser = Depends(get_current_user)):
    conv = await store.get_record("conversations", conv_id, user.organization_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    _CONV_SUBSCRIBERS.setdefault(conv_id, []).append(queue)

    async def _gen():
        try:
            yield f"data: {json.dumps({'type': 'stream.connected', 'conversation_id': conv_id})}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            if conv_id in _CONV_SUBSCRIBERS and queue in _CONV_SUBSCRIBERS[conv_id]:
                _CONV_SUBSCRIBERS[conv_id].remove(queue)

    return StreamingResponse(_gen(), media_type="text/event-stream")


# --- Evidence ---

@app.post("/api/v1/tasks/{task_id}/evidence/upload-intent")
async def upload_intent(task_id: str, mime_type: str = Query(...), file_size_bytes: int = Query(...), request: Request = None, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "") if request else ""
    await _get_task_and_protocol(task_id, user, corr_id)
    if file_size_bytes > settings.max_upload_bytes:
        raise api_error(413, "FILE_TOO_LARGE", f"Max upload size is {settings.max_upload_size_mb} MB", corr_id)
    return {"allowed": True, "upload_url": f"/api/v1/tasks/{task_id}/evidence", "max_size_bytes": settings.max_upload_bytes, "mime_type": mime_type}


@app.post("/api/v1/tasks/{task_id}/evidence", status_code=201)
async def upload_evidence(
    task_id: str,
    request: Request,
    file: UploadFile = File(...),
    source_type: str = Form("image_upload"),
    step_key: str | None = Form(None),
    caption_hint: str | None = Form(None),
    user: AuthenticatedUser = Depends(get_current_user),
):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    data = await file.read()
    mime_type = file.content_type or "application/octet-stream"

    try:
        validate_upload_magic_bytes(file.filename or "upload", mime_type, data)
    except ValueError as exc:
        raise api_error(400, "INVALID_UPLOAD", str(exc), corr_id) from exc

    content_hash = sha256_bytes(data)
    existing_ev = await store.list_records("evidence_items", user.organization_id, {"task_instance_id": task_id})
    dup = next((e for e in existing_ev if e["content_hash"] == content_hash and e.get("step_key") == step_key), None)

    ev_id = str(uuid.uuid4())
    rel_path = store.save_evidence_blob(user.organization_id, ev_id, file.filename or "evidence.bin", data)

    extraction = await extract_from_image_or_doc(
        data=data,
        mime_type=mime_type,
        evidence_id=ev_id,
        protocol=protocol,
        caption_hint=caption_hint,
    )

    ev_rec = await store.upsert_record(
        "evidence_items",
        ev_id,
        user.organization_id,
        {
            "task_instance_id": task_id,
            "step_key": step_key or task.get("current_step_key"),
            "uploader_id": user.user_id,
            "source_type": source_type,
            "mime_type": mime_type,
            "file_size_bytes": len(data),
            "storage_path": rel_path,
            "content_hash": content_hash,
            "perceptual_hash": extraction["quality_indicators"].get("perceptual_hash"),
            "duplicate_of_evidence_id": dup["id"] if dup else None,
            "processing_status": extraction["processing_status"],
            "quality_indicators": extraction["quality_indicators"],
            "ocr_text": extraction["ocr_text"],
            "model_version": extraction["model_version"],
            "security_flags": extraction["security_flags"],
            "captured_at": utc_now_iso(),
        },
    )

    created_obs: list[dict[str, Any]] = []
    for cand in extraction["candidates"]:
        obs_id = str(uuid.uuid4())
        obs_rec = await store.upsert_record(
            "extracted_observations",
            obs_id,
            user.organization_id,
            {
                "task_instance_id": task_id,
                "field_key": cand["field_id"],
                "raw_value": cand["raw_value"],
                "normalized_value": cand["normalized_value"],
                "unit": cand.get("unit"),
                "observation_origin": "ai_extracted",
                "extraction_status": "candidate",
                "confidence": cand.get("confidence"),
                "confidence_method": cand.get("confidence_method", "unavailable"),
                "requires_confirmation": cand.get("requires_confirmation", False),
                "source_evidence_ids": [ev_id],
                "source_location": cand.get("source_location", {}),
                "model_version": cand.get("model_version"),
                "limitations": cand.get("limitations", []),
                "created_by": user.user_id,
            },
        )
        created_obs.append(obs_rec)

    await store.append_audit(
        organization_id=user.organization_id,
        actor_id=user.user_id,
        actor_type="user",
        entity_type="evidence_item",
        entity_id=ev_id,
        action="evidence.uploaded",
        correlation_id=corr_id,
        payload={"task_id": task_id, "status": ev_rec["processing_status"], "content_hash": content_hash},
    )

    val_summary = await _run_task_validation_pipeline(task=task, protocol=protocol, user=user, corr_id=corr_id)
    return {
        "evidence": ev_rec,
        "duplicate_detected": dup is not None,
        "extracted_observations": created_obs,
        "validation": val_summary,
    }


@app.get("/api/v1/tasks/{task_id}/evidence")
async def list_task_evidence(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    await _get_task_and_protocol(task_id, user, corr_id)
    items = await store.list_records("evidence_items", user.organization_id, {"task_instance_id": task_id})
    return {"evidence_items": items}


@app.get("/api/v1/evidence/{evidence_id}")
async def get_evidence(evidence_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    ev = await store.get_record("evidence_items", evidence_id, user.organization_id)
    if not ev:
        raise api_error(404, "EVIDENCE_NOT_FOUND", "Evidence item not found", corr_id)
    await _get_task_and_protocol(ev["task_instance_id"], user, corr_id)
    return {"evidence": ev}


@app.get("/api/v1/evidence/{evidence_id}/processing-status")
async def get_evidence_processing_status(evidence_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    ev = await store.get_record("evidence_items", evidence_id, user.organization_id)
    if not ev:
        raise api_error(404, "EVIDENCE_NOT_FOUND", "Evidence item not found", corr_id)
    return {"evidence_id": evidence_id, "processing_status": ev["processing_status"], "quality_indicators": ev.get("quality_indicators", {})}


@app.get("/api/v1/evidence/{evidence_id}/access-url")
async def get_evidence_access_url(evidence_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    ev = await store.get_record("evidence_items", evidence_id, user.organization_id)
    if not ev:
        raise api_error(404, "EVIDENCE_NOT_FOUND", "Evidence item not found", corr_id)
    await _get_task_and_protocol(ev["task_instance_id"], user, corr_id)
    exp = int(time.time()) + settings.signed_url_ttl_seconds
    signed_token = jwt.encode(
        {"evidence_id": evidence_id, "organization_id": user.organization_id, "exp": exp},
        settings.local_auth_secret,
        algorithm="HS256",
    )
    return {"signed_url": f"/api/v1/evidence/blob/{signed_token}", "expires_in_seconds": settings.signed_url_ttl_seconds}


@app.get("/api/v1/evidence/blob/{token}")
async def download_signed_evidence(token: str):
    try:
        decoded = jwt.decode(token, settings.local_auth_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=403, detail="Expired or invalid signed URL") from exc
    ev = await store.get_record("evidence_items", decoded["evidence_id"], decoded["organization_id"])
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence not found")
    data = store.read_evidence_blob(ev["storage_path"])
    return Response(content=data, media_type=ev["mime_type"])


# --- Observations ---

@app.get("/api/v1/tasks/{task_id}/observations")
async def list_observations(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    await _get_task_and_protocol(task_id, user, corr_id)
    obs = await store.list_records("extracted_observations", user.organization_id, {"task_instance_id": task_id})
    return {"observations": obs}


@app.post("/api/v1/tasks/{task_id}/observations", status_code=201)
async def create_observation(task_id: str, body: ObservationCreateRequest, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    field_defs = {f["id"]: f for s in protocol["steps"] for f in s["fields"]}
    if body.field_key not in field_defs:
        raise api_error(400, "UNKNOWN_FIELD", f"Field '{body.field_key}' is not defined in protocol", corr_id)

    for eid in body.source_evidence_ids:
        ev = await store.get_record("evidence_items", eid, user.organization_id)
        if not ev or ev["task_instance_id"] != task_id:
            raise api_error(400, "INVALID_EVIDENCE_REF", f"Evidence '{eid}' does not belong to task", corr_id)

    fdef = field_defs[body.field_key]
    norm_val = normalize_field_value(body.raw_value, fdef)
    obs_id = str(uuid.uuid4())
    obs = await store.upsert_record(
        "extracted_observations",
        obs_id,
        user.organization_id,
        {
            "task_instance_id": task_id,
            "field_key": body.field_key,
            "raw_value": body.raw_value,
            "normalized_value": norm_val,
            "unit": normalize_unit(body.unit),
            "observation_origin": body.observation_origin,
            "extraction_status": "confirmed",
            "confidence": None,
            "confidence_method": "unavailable",
            "requires_confirmation": False,
            "source_evidence_ids": body.source_evidence_ids,
            "created_by": user.user_id,
        },
    )
    val_summary = await _run_task_validation_pipeline(task=task, protocol=protocol, user=user, corr_id=corr_id)
    return {"observation": obs, "validation": val_summary}


@app.post("/api/v1/observations/{obs_id}/confirm")
async def confirm_observation(obs_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    obs = await store.get_record("extracted_observations", obs_id, user.organization_id)
    if not obs:
        raise api_error(404, "OBSERVATION_NOT_FOUND", "Observation not found", corr_id)
    task, protocol = await _get_task_and_protocol(obs["task_instance_id"], user, corr_id)
    obs["extraction_status"] = "confirmed"
    obs["requires_confirmation"] = False
    await store.upsert_record("extracted_observations", obs_id, user.organization_id, obs)
    val_summary = await _run_task_validation_pipeline(task=task, protocol=protocol, user=user, corr_id=corr_id)
    return {"observation": obs, "validation": val_summary}


@app.post("/api/v1/observations/{obs_id}/correct")
async def correct_observation(obs_id: str, body: ObservationCorrectRequest, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    old_obs = await store.get_record("extracted_observations", obs_id, user.organization_id)
    if not old_obs:
        raise api_error(404, "OBSERVATION_NOT_FOUND", "Observation not found", corr_id)
    task, protocol = await _get_task_and_protocol(old_obs["task_instance_id"], user, corr_id)
    field_defs = {f["id"]: f for s in protocol["steps"] for f in s["fields"]}
    fdef = field_defs.get(old_obs["field_key"], {})

    # Preserve original observation by marking it superseded (non-destructive lineage)
    old_obs["extraction_status"] = "superseded"
    await store.upsert_record("extracted_observations", obs_id, user.organization_id, old_obs)

    new_id = str(uuid.uuid4())
    new_obs = await store.upsert_record(
        "extracted_observations",
        new_id,
        user.organization_id,
        {
            "task_instance_id": old_obs["task_instance_id"],
            "field_key": old_obs["field_key"],
            "raw_value": body.raw_value,
            "normalized_value": normalize_field_value(body.raw_value, fdef),
            "unit": normalize_unit(body.unit or old_obs.get("unit")),
            "observation_origin": "human_entered" if user.role == Role.REVIEWER else "worker_reported",
            "extraction_status": "confirmed",
            "confidence": None,
            "confidence_method": "unavailable",
            "requires_confirmation": False,
            "source_evidence_ids": body.source_evidence_ids,
            "supersedes_id": obs_id,
            "correction_rationale": body.rationale,
            "created_by": user.user_id,
        },
    )
    await store.append_audit(
        organization_id=user.organization_id,
        actor_id=user.user_id,
        actor_type="user",
        entity_type="extracted_observation",
        entity_id=new_id,
        action="observation.corrected",
        correlation_id=corr_id,
        payload={"task_id": task["id"], "supersedes_id": obs_id, "field_key": old_obs["field_key"]},
    )
    val_summary = await _run_task_validation_pipeline(task=task, protocol=protocol, user=user, corr_id=corr_id)
    return {"superseded": old_obs, "corrected": new_obs, "validation": val_summary}


@app.get("/api/v1/observations/{obs_id}/provenance")
async def get_observation_provenance(obs_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    obs = await store.get_record("extracted_observations", obs_id, user.organization_id)
    if not obs:
        raise api_error(404, "OBSERVATION_NOT_FOUND", "Observation not found", corr_id)
    ev_items = [await store.get_record("evidence_items", eid, user.organization_id) for eid in obs.get("source_evidence_ids", [])]
    return {"observation": obs, "supporting_evidence": [e for e in ev_items if e]}


# --- Validation & Clarifications ---

@app.post("/api/v1/tasks/{task_id}/validate")
async def validate_task(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    val_summary = await _run_task_validation_pipeline(task=task, protocol=protocol, user=user, corr_id=corr_id)
    ev = await store.list_records("evidence_items", user.organization_id, {"task_instance_id": task_id})
    escs = await store.list_records("escalations", user.organization_id, {"task_instance_id": task_id})
    readiness = val_summary["readiness"]
    new_state = determine_post_validation_state(
        missing_count=readiness["mandatory_fields_total"] - readiness["mandatory_fields_completed"],
        blocking_contradiction_count=readiness["blocking_contradictions"],
        unreadable_evidence_count=sum(1 for e in ev if e["processing_status"] == "quality_rejected"),
        failed_rule_count=readiness["rules_failed"],
        has_escalation=len(escs) > 0,
    )
    if task["lifecycle_state"] in ("IN_PROGRESS", "AWAITING_EVIDENCE", "AWAITING_CLARIFICATION", "VALIDATING", "DOCUMENTATION_COMPLETE"):
        task["lifecycle_state"] = new_state
        await store.upsert_record("task_instances", task_id, user.organization_id, task)
    return {"task": task, **val_summary}


@app.get("/api/v1/tasks/{task_id}/validation-results")
async def get_validation_results(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    await _get_task_and_protocol(task_id, user, corr_id)
    runs = await store.list_records("validation_runs", user.organization_id, {"task_instance_id": task_id})
    return {"latest_run": runs[-1] if runs else None, "runs": runs}


@app.get("/api/v1/tasks/{task_id}/contradictions")
async def get_contradictions(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    await _get_task_and_protocol(task_id, user, corr_id)
    items = await store.list_records("contradictions", user.organization_id, {"task_instance_id": task_id})
    return {"contradictions": items}


@app.get("/api/v1/tasks/{task_id}/missing-requirements")
async def get_missing_requirements(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    _, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    obs = await store.list_records("extracted_observations", user.organization_id, {"task_instance_id": task_id})
    active_fields = {o["field_key"] for o in obs if o["extraction_status"] in ("confirmed", "candidate")}
    missing = [
        {"step_id": s["id"], "field_id": f["id"], "label": f["label"]}
        for s in protocol["steps"]
        for f in s["fields"]
        if f.get("required") and f["id"] not in active_fields
    ]
    return {"missing_fields": missing}


@app.get("/api/v1/tasks/{task_id}/clarifications")
async def get_clarifications(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    await _get_task_and_protocol(task_id, user, corr_id)
    items = await store.list_records("clarification_requests", user.organization_id, {"task_instance_id": task_id})
    return {"clarifications": items}


@app.post("/api/v1/clarifications/{clar_id}/respond")
async def respond_clarification(clar_id: str, body: ClarificationResponseRequest, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    clar = await store.get_record("clarification_requests", clar_id, user.organization_id)
    if not clar:
        raise api_error(404, "CLARIFICATION_NOT_FOUND", "Clarification request not found", corr_id)
    task, protocol = await _get_task_and_protocol(clar["task_instance_id"], user, corr_id)

    # If a corrected value is supplied for a conflicting field, supersede conflicting candidate/older observations
    if body.corrected_field_key and body.corrected_value:
        obs_list = await store.list_records("extracted_observations", user.organization_id, {"task_instance_id": task["id"], "field_key": body.corrected_field_key})
        superseded_ids = []
        for o in obs_list:
            if o["extraction_status"] in ("candidate", "confirmed"):
                o["extraction_status"] = "superseded"
                await store.upsert_record("extracted_observations", o["id"], user.organization_id, o)
                superseded_ids.append(o["id"])

        ev_id = body.replacement_evidence_id
        if not ev_id:
            # Record clarification text as evidence
            ev_id = str(uuid.uuid4())
            b = body.response_text.encode("utf-8")
            rel = store.save_evidence_blob(user.organization_id, ev_id, "clarification.txt", b)
            await store.upsert_record(
                "evidence_items",
                ev_id,
                user.organization_id,
                {
                    "task_instance_id": task["id"],
                    "uploader_id": user.user_id,
                    "source_type": "text_note",
                    "mime_type": "text/plain",
                    "file_size_bytes": len(b),
                    "storage_path": rel,
                    "content_hash": sha256_bytes(b),
                    "processing_status": "completed",
                    "quality_indicators": {"readable": True},
                    "captured_at": utc_now_iso(),
                },
            )

        fdef = next((f for s in protocol["steps"] for f in s["fields"] if f["id"] == body.corrected_field_key), {})
        await store.upsert_record(
            "extracted_observations",
            str(uuid.uuid4()),
            user.organization_id,
            {
                "task_instance_id": task["id"],
                "field_key": body.corrected_field_key,
                "raw_value": body.corrected_value,
                "normalized_value": normalize_field_value(body.corrected_value, fdef),
                "unit": normalize_unit(body.corrected_unit),
                "observation_origin": "worker_reported",
                "extraction_status": "confirmed",
                "confidence": None,
                "confidence_method": "unavailable",
                "requires_confirmation": False,
                "source_evidence_ids": [ev_id],
                "supersedes_id": superseded_ids[-1] if superseded_ids else None,
                "created_by": user.user_id,
            },
        )

    clar["status"] = "resolved"
    clar["response_text"] = body.response_text
    clar["responded_by"] = user.user_id
    clar["responded_at"] = utc_now_iso()
    await store.upsert_record("clarification_requests", clar_id, user.organization_id, clar)

    val_summary = await _run_task_validation_pipeline(task=task, protocol=protocol, user=user, corr_id=corr_id)
    return {"clarification": clar, "validation": val_summary}


# --- Dossiers & Export ---

@app.post("/api/v1/tasks/{task_id}/dossiers", status_code=201)
async def generate_dossier(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    org_id = user.organization_id
    val_summary = await _run_task_validation_pipeline(task=task, protocol=protocol, user=user, corr_id=corr_id)

    existing_dossiers = await store.list_records("dossiers", org_id, {"task_instance_id": task_id})
    dossier_rec = existing_dossiers[0] if existing_dossiers else await store.upsert_record(
        "dossiers",
        str(uuid.uuid4()),
        org_id,
        {"task_instance_id": task_id, "latest_version_number": 0},
    )
    ver_num = dossier_rec["latest_version_number"] + 1

    obs = await store.list_records("extracted_observations", org_id, {"task_instance_id": task_id})
    ev = await store.list_records("evidence_items", org_id, {"task_instance_id": task_id})
    clars = await store.list_records("clarification_requests", org_id, {"task_instance_id": task_id})
    escs = await store.list_records("escalations", org_id, {"task_instance_id": task_id})
    reviews = await store.list_records("reviews", org_id, {"dossier_id": dossier_rec["id"]})
    audits = await store.list_audit_events(org_id, task_id)

    built = build_dossier_payload(
        dossier_id=dossier_rec["id"],
        version_number=ver_num,
        task=task,
        protocol=protocol,
        evidence_items=ev,
        observations=obs,
        validation_results=val_summary["results"],
        readiness=val_summary["readiness"],
        contradictions=val_summary["contradictions"],
        clarifications=clars,
        escalations=escs,
        reviews=reviews,
        audit_events=audits,
        worker_info={"assigned_worker_id": task.get("assigned_worker_id")},
    )

    dv_id = str(uuid.uuid4())
    dv = await store.upsert_record(
        "dossier_versions",
        dv_id,
        org_id,
        {
            "dossier_id": dossier_rec["id"],
            "version_number": ver_num,
            "protocol_version_id": task["protocol_version_id"],
            "dossier_payload": built["dossier_payload"],
            "content_hash": built["content_hash"],
            "evidence_manifest": built["evidence_manifest"],
            "evidence_manifest_hash": built["evidence_manifest_hash"],
            "generated_by": user.user_id,
            "generated_at": built["generated_at"],
        },
    )
    dossier_rec["latest_version_number"] = ver_num
    await store.upsert_record("dossiers", dossier_rec["id"], org_id, dossier_rec)
    await store.append_audit(
        organization_id=org_id,
        actor_id=user.user_id,
        actor_type="user",
        entity_type="dossier_version",
        entity_id=dv_id,
        action="dossier.generated",
        correlation_id=corr_id,
        payload={"task_id": task_id, "version_number": ver_num, "content_hash": built["content_hash"]},
    )
    return {"dossier": dossier_rec, "version": dv}


@app.get("/api/v1/dossiers/{dossier_id}")
async def get_dossier(dossier_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    dossier = await store.get_record("dossiers", dossier_id, user.organization_id)
    if not dossier:
        raise api_error(404, "DOSSIER_NOT_FOUND", "Dossier not found", corr_id)
    versions = await store.list_records("dossier_versions", user.organization_id, {"dossier_id": dossier_id})
    return {"dossier": dossier, "latest_version": versions[-1] if versions else None}


@app.get("/api/v1/dossiers/{dossier_id}/versions")
async def get_dossier_versions(dossier_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    dossier = await store.get_record("dossiers", dossier_id, user.organization_id)
    if not dossier:
        raise api_error(404, "DOSSIER_NOT_FOUND", "Dossier not found", corr_id)
    versions = await store.list_records("dossier_versions", user.organization_id, {"dossier_id": dossier_id})
    return {"versions": versions}


@app.get("/api/v1/dossiers/{dossier_id}/export")
async def export_dossier(dossier_id: str, format: str = Query("json", pattern="^(json|csv|pdf)$"), request: Request = None, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "") if request else ""
    versions = await store.list_records("dossier_versions", user.organization_id, {"dossier_id": dossier_id})
    if not versions:
        raise api_error(404, "DOSSIER_NOT_FOUND", "No dossier version found", corr_id)
    latest = versions[-1]
    if format == "json":
        return JSONResponse(content=latest["dossier_payload"])
    if format == "csv":
        csv_text = export_dossier_csv(latest["dossier_payload"])
        return Response(content=csv_text, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="karma-dossier-{dossier_id}.csv"'})
    pdf_bytes = render_dossier_pdf(latest["dossier_payload"], latest["content_hash"])
    return Response(content=pdf_bytes, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="karma-dossier-{dossier_id}.pdf"'})


@app.get("/api/v1/dossiers/{dossier_id}/evidence-manifest")
async def get_evidence_manifest(dossier_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    versions = await store.list_records("dossier_versions", user.organization_id, {"dossier_id": dossier_id})
    if not versions:
        raise api_error(404, "DOSSIER_NOT_FOUND", "Dossier not found", corr_id)
    latest = versions[-1]
    return {"evidence_manifest": latest["evidence_manifest"], "evidence_manifest_hash": latest["evidence_manifest_hash"]}


# --- KARMA Review ---

@app.get("/api/v1/reviews/queue")
async def review_queue(user: AuthenticatedUser = Depends(require_roles(Role.REVIEWER, Role.SUPERVISOR, Role.ORG_ADMIN, Role.PLATFORM_ADMIN))):
    tasks = await store.list_records("task_instances", user.organization_id)
    dossiers = await store.list_records("dossiers", user.organization_id)
    by_task = {d["task_instance_id"]: d for d in dossiers}
    queue = []
    for t in tasks:
        if t["lifecycle_state"] in ("READY_FOR_REVIEW", "SUBMITTED", "UNDER_REVIEW", "CLARIFICATION_REQUESTED", "RESUBMITTED", "REVIEW_RECORDED"):
            queue.append({"task": t, "dossier": by_task.get(t["id"])})
    return {"queue": queue}


@app.post("/api/v1/dossiers/{dossier_id}/reviews")
async def open_review(dossier_id: str, request: Request, user: AuthenticatedUser = Depends(require_roles(Role.REVIEWER, Role.SUPERVISOR, Role.ORG_ADMIN))):
    corr_id = getattr(request.state, "correlation_id", "")
    dossier = await store.get_record("dossiers", dossier_id, user.organization_id)
    if not dossier:
        raise api_error(404, "DOSSIER_NOT_FOUND", "Dossier not found", corr_id)
    task = await store.get_record("task_instances", dossier["task_instance_id"], user.organization_id)
    if task and task["lifecycle_state"] in ("SUBMITTED", "RESUBMITTED"):
        task["lifecycle_state"] = "UNDER_REVIEW"
        await store.upsert_record("task_instances", task["id"], user.organization_id, task)
    rev = await store.upsert_record(
        "reviews",
        str(uuid.uuid4()),
        user.organization_id,
        {
            "dossier_id": dossier_id,
            "reviewer_id": user.user_id,
            "outcome": "in_progress",
            "human_rationale": "Review opened by authorized reviewer.",
            "reviewed_at": utc_now_iso(),
        },
    )
    return {"review": rev, "task": task}


@app.post("/api/v1/dossiers/{dossier_id}/comments")
async def add_review_comment(dossier_id: str, body: ReviewCommentRequest, request: Request, user: AuthenticatedUser = Depends(require_roles(Role.REVIEWER, Role.SUPERVISOR, Role.ORG_ADMIN))):
    corr_id = getattr(request.state, "correlation_id", "")
    dossier = await store.get_record("dossiers", dossier_id, user.organization_id)
    if not dossier:
        raise api_error(404, "DOSSIER_NOT_FOUND", "Dossier not found", corr_id)
    c = await store.upsert_record(
        "review_comments",
        str(uuid.uuid4()),
        user.organization_id,
        {
            "dossier_id": dossier_id,
            "author_id": user.user_id,
            "author_name": user.full_name,
            "target_type": body.target_type,
            "target_id": body.target_id,
            "comment_text": body.comment_text,
        },
    )
    return {"comment": c}


@app.post("/api/v1/dossiers/{dossier_id}/request-clarification")
async def reviewer_request_clarification(dossier_id: str, body: ReviewCommentRequest, request: Request, user: AuthenticatedUser = Depends(require_roles(Role.REVIEWER, Role.SUPERVISOR))):
    corr_id = getattr(request.state, "correlation_id", "")
    dossier = await store.get_record("dossiers", dossier_id, user.organization_id)
    if not dossier:
        raise api_error(404, "DOSSIER_NOT_FOUND", "Dossier not found", corr_id)
    task = await store.get_record("task_instances", dossier["task_instance_id"], user.organization_id)
    if task:
        task["lifecycle_state"] = "CLARIFICATION_REQUESTED"
        await store.upsert_record("task_instances", task["id"], user.organization_id, task)
    clar = await store.upsert_record(
        "clarification_requests",
        str(uuid.uuid4()),
        user.organization_id,
        {
            "task_instance_id": dossier["task_instance_id"],
            "issue_type": "reviewer_request",
            "field_key": body.target_id,
            "question_text": body.comment_text,
            "why_it_matters": "Requested by qualified human reviewer during dossier inspection.",
            "status": "open",
            "requested_by": user.user_id,
        },
    )
    return {"clarification": clar, "task": task}


@app.post("/api/v1/dossiers/{dossier_id}/record-outcome")
async def record_review_outcome(dossier_id: str, body: ReviewOutcomeRequest, request: Request, user: AuthenticatedUser = Depends(require_roles(Role.REVIEWER, Role.ORG_ADMIN))):
    corr_id = getattr(request.state, "correlation_id", "")
    dossier = await store.get_record("dossiers", dossier_id, user.organization_id)
    if not dossier:
        raise api_error(404, "DOSSIER_NOT_FOUND", "Dossier not found", corr_id)
    task = await store.get_record("task_instances", dossier["task_instance_id"], user.organization_id)
    if task:
        task["lifecycle_state"] = "REVIEW_RECORDED"
        await store.upsert_record("task_instances", task["id"], user.organization_id, task)
    rev = await store.upsert_record(
        "reviews",
        str(uuid.uuid4()),
        user.organization_id,
        {
            "dossier_id": dossier_id,
            "reviewer_id": user.user_id,
            "reviewer_name": user.full_name,
            "outcome": body.outcome,
            "human_rationale": body.human_rationale,
            "conclusion_author_type": "authorized_human_reviewer",
            "reviewed_at": utc_now_iso(),
        },
    )
    await store.append_audit(
        organization_id=user.organization_id,
        actor_id=user.user_id,
        actor_type="user",
        entity_type="review",
        entity_id=rev["id"],
        action="review.outcome_recorded",
        correlation_id=corr_id,
        payload={"dossier_id": dossier_id, "outcome": body.outcome},
    )
    return {"review": rev, "task": task}


# --- KARMA Trace (Evidence Knowledge Graph & Audit Replay) ---

@app.get("/api/v1/tasks/{task_id}/graph")
async def get_task_evidence_graph(task_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    task, protocol = await _get_task_and_protocol(task_id, user, corr_id)
    org_id = user.organization_id
    ev = await store.list_records("evidence_items", org_id, {"task_instance_id": task_id})
    obs = await store.list_records("extracted_observations", org_id, {"task_instance_id": task_id})
    val_runs = await store.list_records("validation_runs", org_id, {"task_instance_id": task_id})
    val_results = val_runs[-1]["results"] if val_runs else []
    conflicts = await store.list_records("contradictions", org_id, {"task_instance_id": task_id})
    escs = await store.list_records("escalations", org_id, {"task_instance_id": task_id})
    dossiers = await store.list_records("dossiers", org_id, {"task_instance_id": task_id})
    reviews = await store.list_records("reviews", org_id, {"dossier_id": dossiers[0]["id"]}) if dossiers else []
    graph = build_evidence_knowledge_graph(
        task=task,
        protocol=protocol,
        evidence_items=ev,
        observations=obs,
        validation_results=val_results,
        contradictions=conflicts,
        escalations=escs,
        reviews=reviews,
    )
    audits = await store.list_audit_events(org_id, task_id)
    return {"graph": graph, "audit_events": audits}


# --- KARMA Studio (Restricted Protocols) ---

@app.get("/api/v1/protocols")
async def list_protocols(user: AuthenticatedUser = Depends(get_current_user)):
    protocols = await store.list_records("protocols", user.organization_id)
    versions = await store.list_records("protocol_versions", user.organization_id)
    return {"protocols": protocols, "versions": versions}


@app.post("/api/v1/protocols", status_code=201)
async def create_protocol(body: CreateProtocolRequest, request: Request, user: AuthenticatedUser = Depends(require_roles(Role.ORG_ADMIN, Role.PLATFORM_ADMIN))):
    corr_id = getattr(request.state, "correlation_id", "")
    try:
        validate_protocol_definition(body.definition)
    except Exception as exc:
        raise api_error(400, "INVALID_PROTOCOL_SCHEMA", str(exc), corr_id) from exc

    proto_id = str(uuid.uuid4())
    pv_id = str(uuid.uuid4())
    proto = await store.upsert_record(
        "protocols",
        proto_id,
        user.organization_id,
        {
            "protocol_key": body.definition["protocol_id"],
            "title": body.definition["title"],
            "source_type": body.definition["source_type"],
            "is_locked": settings.karma_competition_lock,
        },
    )
    pv = await store.upsert_record(
        "protocol_versions",
        pv_id,
        user.organization_id,
        {
            "protocol_id": proto_id,
            "semver": body.definition["version"],
            "status": body.definition.get("status", "draft"),
            "definition": body.definition,
        },
    )
    return {"protocol": proto, "version": pv}


@app.post("/api/v1/protocol-versions/{pv_id}/publish")
async def publish_protocol_version(pv_id: str, request: Request, user: AuthenticatedUser = Depends(require_roles(Role.ORG_ADMIN, Role.PLATFORM_ADMIN))):
    corr_id = getattr(request.state, "correlation_id", "")
    pv = await store.get_record("protocol_versions", pv_id, user.organization_id)
    if not pv:
        raise api_error(404, "PROTOCOL_VERSION_NOT_FOUND", "Protocol version not found", corr_id)
    validate_protocol_definition(pv["definition"])
    pv["status"] = "published"
    pv["published_at"] = utc_now_iso()
    pv["published_by"] = user.user_id
    await store.upsert_record("protocol_versions", pv_id, user.organization_id, pv)
    return {"version": pv}


# --- KARMA Command (Operational Analytics) ---

@app.get("/api/v1/command/overview")
async def command_overview(user: AuthenticatedUser = Depends(require_roles(Role.SUPERVISOR, Role.ORG_ADMIN, Role.PLATFORM_ADMIN, Role.REVIEWER))):
    org_id = user.organization_id
    tasks = await store.list_records("task_instances", org_id)
    contradictions = await store.list_records("contradictions", org_id)
    escalations = await store.list_records("escalations", org_id)
    dossiers = await store.list_records("dossiers", org_id)
    inference_events = await store.list_records("inference_events", org_id)
    return {
        "metrics": {
            "total_tasks": len(tasks),
            "tasks_in_progress": sum(1 for t in tasks if t["lifecycle_state"] in ("IN_PROGRESS", "AWAITING_EVIDENCE", "AWAITING_CLARIFICATION")),
            "submitted_or_review": sum(1 for t in tasks if t["lifecycle_state"] in ("SUBMITTED", "UNDER_REVIEW", "RESUBMITTED")),
            "review_recorded": sum(1 for t in tasks if t["lifecycle_state"] == "REVIEW_RECORDED"),
            "open_contradictions": sum(1 for c in contradictions if c["status"] in ("open", "awaiting_clarification")),
            "open_escalations": sum(1 for e in escalations if e["status"] == "open"),
            "total_dossiers": len(dossiers),
            "inference_calls": len(inference_events),
        },
        "tasks": tasks,
        "escalations": escalations,
    }


# --- KARMA Labs (Evaluation & Benchmarking) ---

@app.get("/api/v1/evaluation/datasets")
async def list_eval_datasets(user: AuthenticatedUser = Depends(get_current_user)):
    datasets = await store.list_records("evaluation_datasets", user.organization_id)
    return {"datasets": datasets}


@app.post("/api/v1/evaluation/runs", status_code=201)
async def create_eval_run(
    body: EvalRunRequest,
    request: Request,
    user: AuthenticatedUser = Depends(require_roles(Role.EVAL_ENGINEER, Role.ORG_ADMIN, Role.PLATFORM_ADMIN, Role.SUPERVISOR)),
):
    corr_id = getattr(request.state, "correlation_id", "")
    eval_output = run_evaluation_suite(system_variant=body.system_variant, split_filter=body.split_filter)
    run_id = str(uuid.uuid4())
    run_rec = await store.upsert_record(
        "evaluation_runs",
        run_id,
        user.organization_id,
        {
            "dataset_key": eval_output["dataset_key"],
            "system_variant": body.system_variant,
            "split_filter": body.split_filter,
            "aggregate_metrics": eval_output["aggregate_metrics"],
            "results": eval_output["results"],
            "status": "completed",
            "started_by": user.user_id,
            "completed_at": utc_now_iso(),
        },
    )
    await store.append_audit(
        organization_id=user.organization_id,
        actor_id=user.user_id,
        actor_type="user",
        entity_type="evaluation_run",
        entity_id=run_id,
        action="evaluation.run_completed",
        correlation_id=corr_id,
        payload={"variant": body.system_variant, "metrics": eval_output["aggregate_metrics"]},
    )
    return {"run": run_rec}


@app.get("/api/v1/evaluation/runs/{run_id}")
async def get_eval_run(run_id: str, request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    corr_id = getattr(request.state, "correlation_id", "")
    run = await store.get_record("evaluation_runs", run_id, user.organization_id)
    if not run:
        raise api_error(404, "EVAL_RUN_NOT_FOUND", "Evaluation run not found", corr_id)
    return {"run": run}


@app.get("/api/v1/evaluation/metrics")
async def get_eval_metrics(user: AuthenticatedUser = Depends(get_current_user)):
    runs = await store.list_records("evaluation_runs", user.organization_id)
    summaries = [
        {
            "id": r["id"],
            "system_variant": r["system_variant"],
            "split_filter": r.get("split_filter"),
            "aggregate_metrics": r["aggregate_metrics"],
            "completed_at": r.get("completed_at"),
        }
        for r in runs
    ]
    return {"runs": summaries}
