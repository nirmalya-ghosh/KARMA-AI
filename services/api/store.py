from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import aiosqlite

from common import Role, compute_audit_event_hash, settings, utc_now_iso
from evaluation.labs import generate_benchmark_dataset
from workflow.protocol_and_authority import load_default_synthetic_protocol

ORG_DEMO_ID = "00000000-0000-4000-8000-000000000001"
ORG_OTHER_ID = "00000000-0000-4000-8000-000000000002"

DEMO_USERS: dict[str, dict[str, str]] = {
    "worker@karma-demo.local": {
        "user_id": "10000000-0000-4000-8000-000000000001",
        "full_name": "Aarav Das (Field Worker)",
        "organization_id": ORG_DEMO_ID,
        "role": Role.WORKER.value,
        "preferred_language": "bn",
    },
    "reviewer@karma-demo.local": {
        "user_id": "10000000-0000-4000-8000-000000000002",
        "full_name": "Dr. Meera Sen (Qualified Reviewer)",
        "organization_id": ORG_DEMO_ID,
        "role": Role.REVIEWER.value,
        "preferred_language": "en",
    },
    "supervisor@karma-demo.local": {
        "user_id": "10000000-0000-4000-8000-000000000003",
        "full_name": "Rohan Verma (Field Supervisor)",
        "organization_id": ORG_DEMO_ID,
        "role": Role.SUPERVISOR.value,
        "preferred_language": "hi",
    },
    "admin@karma-demo.local": {
        "user_id": "10000000-0000-4000-8000-000000000004",
        "full_name": "Priya Nair (Organization Admin)",
        "organization_id": ORG_DEMO_ID,
        "role": Role.ORG_ADMIN.value,
        "preferred_language": "en",
    },
    "eval@karma-demo.local": {
        "user_id": "10000000-0000-4000-8000-000000000005",
        "full_name": "Kabir Patnaik (Evaluation Engineer)",
        "organization_id": ORG_DEMO_ID,
        "role": Role.EVAL_ENGINEER.value,
        "preferred_language": "or",
    },
    "other-org@karma-demo.local": {
        "user_id": "20000000-0000-4000-8000-000000000001",
        "full_name": "Isolated Tenant User",
        "organization_id": ORG_OTHER_ID,
        "role": Role.WORKER.value,
        "preferred_language": "en",
    },
}


class KarmaStore:
    """Async persistent repository backed by SQLite locally (and Supabase-compatible schema)."""

    def __init__(self, db_path: str | None = None, storage_dir: str | None = None) -> None:
        self.db_path = db_path or settings.local_db_path
        self.storage_dir = Path(storage_dir or settings.local_storage_dir)

    async def init(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(
                """
                PRAGMA journal_mode=WAL;
                PRAGMA foreign_keys=ON;

                CREATE TABLE IF NOT EXISTS kv_records (
                    table_name TEXT NOT NULL,
                    id TEXT NOT NULL,
                    organization_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (table_name, id)
                );
                CREATE INDEX IF NOT EXISTS idx_kv_org ON kv_records(table_name, organization_id);

                CREATE TABLE IF NOT EXISTS audit_events (
                    id TEXT PRIMARY KEY,
                    organization_id TEXT NOT NULL,
                    actor_id TEXT,
                    actor_type TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    correlation_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    prev_event_hash TEXT,
                    event_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_audit_org ON audit_events(organization_id, created_at);
                """
            )
            await db.commit()
        await self._seed_defaults()

    async def _seed_defaults(self) -> None:
        orgs = await self.list_records("organizations", ORG_DEMO_ID)
        if not orgs:
            await self.upsert_record(
                "organizations",
                ORG_DEMO_ID,
                ORG_DEMO_ID,
                {"id": ORG_DEMO_ID, "name": "KARMA Demo Field Operations", "slug": "karma-demo-ops"},
            )
            await self.upsert_record(
                "organizations",
                ORG_OTHER_ID,
                ORG_OTHER_ID,
                {"id": ORG_OTHER_ID, "name": "External Isolated Tenant", "slug": "external-tenant"},
            )

        protocols = await self.list_records("protocols", ORG_DEMO_ID)
        if not protocols:
            proto_def = load_default_synthetic_protocol()
            proto_id = "30000000-0000-4000-8000-000000000001"
            pv_id = "30000000-0000-4000-8000-000000000002"
            await self.upsert_record(
                "protocols",
                proto_id,
                ORG_DEMO_ID,
                {
                    "id": proto_id,
                    "organization_id": ORG_DEMO_ID,
                    "protocol_key": proto_def["protocol_id"],
                    "title": proto_def["title"],
                    "source_type": proto_def["source_type"],
                    "is_locked": True,
                },
            )
            await self.upsert_record(
                "protocol_versions",
                pv_id,
                ORG_DEMO_ID,
                {
                    "id": pv_id,
                    "organization_id": ORG_DEMO_ID,
                    "protocol_id": proto_id,
                    "semver": proto_def["version"],
                    "status": "published",
                    "definition": proto_def,
                },
            )
            task_id = "40000000-0000-4000-8000-000000000001"
            await self.upsert_record(
                "task_instances",
                task_id,
                ORG_DEMO_ID,
                {
                    "id": task_id,
                    "organization_id": ORG_DEMO_ID,
                    "protocol_version_id": pv_id,
                    "task_code": "SYNTH-TASK-001",
                    "title": "Synthetic Field Unit Verification #001 (Demo)",
                    "description": proto_def["description"],
                    "lifecycle_state": "ASSIGNED",
                    "current_step_key": "step-001",
                    "assigned_worker_id": DEMO_USERS["worker@karma-demo.local"]["user_id"],
                    "assigned_reviewer_id": DEMO_USERS["reviewer@karma-demo.local"]["user_id"],
                    "version": 1,
                },
            )
            await self.append_audit(
                organization_id=ORG_DEMO_ID,
                actor_id=DEMO_USERS["supervisor@karma-demo.local"]["user_id"],
                actor_type="system",
                entity_type="task_instance",
                entity_id=task_id,
                action="task.seeded",
                correlation_id="seed-init",
                payload={"protocol_key": proto_def["protocol_id"], "source_type": "synthetic"},
            )

        datasets = await self.list_records("evaluation_datasets", ORG_DEMO_ID)
        if not datasets:
            ds = generate_benchmark_dataset()
            await self.upsert_record(
                "evaluation_datasets",
                "50000000-0000-4000-8000-000000000001",
                ORG_DEMO_ID,
                {
                    "id": "50000000-0000-4000-8000-000000000001",
                    "organization_id": ORG_DEMO_ID,
                    "dataset_key": ds["dataset_key"],
                    "name": ds["name"],
                    "source_provenance": ds["source_provenance"],
                    "license_or_permission": ds["license_or_permission"],
                    "known_limitations": ds["known_limitations"],
                    "total_cases": ds["total_cases"],
                },
            )

    async def upsert_record(
        self, table_name: str, record_id: str, organization_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        now = utc_now_iso()
        data = {**payload, "id": record_id, "organization_id": organization_id}
        data.setdefault("created_at", now)
        data["updated_at"] = now
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO kv_records (table_name, id, organization_id, payload_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(table_name, id) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (table_name, record_id, organization_id, json.dumps(data), data["created_at"], now),
            )
            await db.commit()
        return data

    async def get_record(self, table_name: str, record_id: str, organization_id: str) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT payload_json FROM kv_records WHERE table_name = ? AND id = ? AND organization_id = ?",
                (table_name, record_id, organization_id),
            ) as cursor:
                row = await cursor.fetchone()
        return json.loads(row[0]) if row else None

    async def list_records(
        self,
        table_name: str,
        organization_id: str,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT payload_json FROM kv_records WHERE table_name = ? AND organization_id = ? ORDER BY created_at ASC",
                (table_name, organization_id),
            ) as cursor:
                rows = await cursor.fetchall()
        items = [json.loads(r[0]) for r in rows]
        if filters:
            for k, v in filters.items():
                items = [item for item in items if item.get(k) == v]
        return items

    async def append_audit(
        self,
        *,
        organization_id: str,
        actor_id: str | None,
        actor_type: str,
        entity_type: str,
        entity_id: str,
        action: str,
        correlation_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        created_at = utc_now_iso()
        event_id = str(uuid.uuid4())
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT event_hash FROM audit_events WHERE organization_id = ? ORDER BY rowid DESC LIMIT 1",
                (organization_id,),
            ) as cursor:
                row = await cursor.fetchone()
            prev_hash = row[0] if row else None
            event_hash = compute_audit_event_hash(
                organization_id=organization_id,
                actor_id=actor_id,
                actor_type=actor_type,
                entity_type=entity_type,
                entity_id=entity_id,
                action=action,
                correlation_id=correlation_id,
                payload=payload,
                created_at=created_at,
                prev_event_hash=prev_hash,
            )
            await db.execute(
                """
                INSERT INTO audit_events (id, organization_id, actor_id, actor_type, entity_type, entity_id, action, correlation_id, payload_json, prev_event_hash, event_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    organization_id,
                    actor_id,
                    actor_type,
                    entity_type,
                    entity_id,
                    action,
                    correlation_id,
                    json.dumps(payload),
                    prev_hash,
                    event_hash,
                    created_at,
                ),
            )
            await db.commit()
        return {
            "id": event_id,
            "organization_id": organization_id,
            "actor_id": actor_id,
            "actor_type": actor_type,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "correlation_id": correlation_id,
            "payload": payload,
            "prev_event_hash": prev_hash,
            "event_hash": event_hash,
            "created_at": created_at,
        }

    async def list_audit_events(self, organization_id: str, entity_id: str | None = None) -> list[dict[str, Any]]:
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT id, organization_id, actor_id, actor_type, entity_type, entity_id, action, correlation_id, payload_json, prev_event_hash, event_hash, created_at FROM audit_events WHERE organization_id = ? ORDER BY rowid ASC",
                (organization_id,),
            ) as cursor:
                rows = await cursor.fetchall()
        events = [
            {
                "id": r[0],
                "organization_id": r[1],
                "actor_id": r[2],
                "actor_type": r[3],
                "entity_type": r[4],
                "entity_id": r[5],
                "action": r[6],
                "correlation_id": r[7],
                "payload": json.loads(r[8]),
                "prev_event_hash": r[9],
                "event_hash": r[10],
                "created_at": r[11],
            }
            for r in rows
        ]
        if entity_id:
            events = [e for e in events if e["entity_id"] == entity_id or e["payload"].get("task_id") == entity_id]
        return events

    def save_evidence_blob(self, organization_id: str, evidence_id: str, filename: str, data: bytes) -> str:
        safe_name = Path(filename).name
        rel_path = f"{organization_id}/{evidence_id}_{safe_name}"
        full_path = self.storage_dir / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(data)
        return rel_path

    def read_evidence_blob(self, rel_path: str) -> bytes:
        full_path = (self.storage_dir / rel_path).resolve()
        if not str(full_path).startswith(str(self.storage_dir.resolve())):
            raise PermissionError("Path traversal blocked")
        return full_path.read_bytes()


store = KarmaStore()
