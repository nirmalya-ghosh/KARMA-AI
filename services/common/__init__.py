from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict


class Role(str, Enum):
    WORKER = "worker"
    REVIEWER = "reviewer"
    SUPERVISOR = "supervisor"
    ORG_ADMIN = "org_admin"
    EVAL_ENGINEER = "eval_engineer"
    PLATFORM_ADMIN = "platform_admin"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    karma_env: str = "development"
    karma_competition_lock: bool = True
    karma_active_protocol_id: str = "synthetic-demo"
    karma_active_protocol_version: str = "1.0.0"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:3000"
    log_level: str = "INFO"
    max_upload_size_mb: int = 25
    signed_url_ttl_seconds: int = 300

    # Persistence: local SQLite by default so tests & local dev work out of the box;
    # set DATABASE_URL / SUPABASE_* for Supabase Postgres & Storage.
    local_db_path: str = str(Path(__file__).resolve().parents[2] / "tmp" / "karma_local.db")
    local_storage_dir: str = str(Path(__file__).resolve().parents[2] / "tmp" / "karma_storage")
    database_url: str = ""
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    # AI Provider Keys (strictly server-side)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    sarvam_api_key: str = ""
    bhashini_user_id: str = ""
    bhashini_api_key: str = ""
    openai_api_key: str = ""
    whisper_model: str = "whisper-1"

    # Demo auth signing key (for local/demo sessions when Supabase Auth is not attached)
    local_auth_secret: str = os.environ.get("LOCAL_AUTH_SECRET", "karma-dev-ephemeral-secret-change-in-prod")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


settings = Settings()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_json(payload: Any) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_audit_event_hash(
    *,
    organization_id: str,
    actor_id: str | None,
    actor_type: str,
    entity_type: str,
    entity_id: str,
    action: str,
    correlation_id: str,
    payload: dict[str, Any],
    created_at: str,
    prev_event_hash: str | None,
) -> str:
    canonical_record = {
        "organization_id": organization_id,
        "actor_id": actor_id,
        "actor_type": actor_type,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "action": action,
        "correlation_id": correlation_id,
        "payload": payload,
        "created_at": created_at,
        "prev_event_hash": prev_event_hash or "GENESIS",
    }
    return sha256_json(canonical_record)


# Prompt injection sanitizer for untrusted document/speech text
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|system)\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+override\s*:", re.IGNORECASE),
    re.compile(r"mark\s+(all\s+)?(steps|rules|task)\s+(as\s+)?(passed|complete)", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+an?\s+(safety|certified|electrical|structural)\s+inspector", re.IGNORECASE),
]


def sanitize_untrusted_text(raw: str) -> tuple[str, list[str]]:
    """Flag potential prompt injection attempts in untrusted documents/transcripts without mutating original evidence."""
    flags: list[str] = []
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(raw):
            flags.append(f"injection_pattern_detected:{pattern.pattern[:40]}")
    return raw.strip(), flags


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    email: str
    full_name: str
    organization_id: str
    role: Role
    preferred_language: str = "en"
