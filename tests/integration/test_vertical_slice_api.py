from __future__ import annotations

import io
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from api.main import app
from api.store import store


def _make_png(crisp: bool = True) -> bytes:
    img = Image.new("RGB", (320, 240), color=(220, 220, 220) if crisp else (120, 120, 120))
    if crisp:
        draw = ImageDraw.Draw(img)
        for y in range(20, 220, 12):
            draw.line([(20, y), (300, y)], fill=(15, 15, 15), width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def client(tmp_path):
    store.db_path = str(tmp_path / "test_karma.db")
    store.storage_dir = tmp_path / "storage"
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/demo-session", json={"email": email})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_full_worker_to_reviewer_vertical_slice_and_labs(client: TestClient):
    worker_hdrs = _login(client, "worker@karma-demo.local")
    reviewer_hdrs = _login(client, "reviewer@karma-demo.local")
    eval_hdrs = _login(client, "eval@karma-demo.local")

    # 1. Worker lists assigned task
    tasks_resp = client.get("/api/v1/tasks", headers=worker_hdrs)
    assert tasks_resp.status_code == 200
    task_id = tasks_resp.json()["tasks"][0]["id"]

    # 2. Start task & open conversation
    assert client.post(f"/api/v1/tasks/{task_id}/start", headers=worker_hdrs).status_code == 200
    conv_resp = client.post(f"/api/v1/tasks/{task_id}/conversations", headers=worker_hdrs)
    assert conv_resp.status_code == 200
    conv_id = conv_resp.json()["conversation"]["id"]

    # 3. Worker sends code-mixed turn with self-correction
    turn1 = client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=worker_hdrs,
        json={"text": "Serial number 2481, sorry 2487, primary reading 230 V, secondary reading 228 V, log reference LOG-901, anomaly none.", "language": "bn"},
    )
    assert turn1.status_code == 200
    assert any(o["normalized_value"] == "2487" for o in turn1.json()["extracted"])

    # 4. Blurry image rejected by Quality Gate
    blur_upload = client.post(
        f"/api/v1/tasks/{task_id}/evidence",
        headers=worker_hdrs,
        files={"file": ("blur.png", _make_png(crisp=False), "image/png")},
        data={"source_type": "camera", "step_key": "step-001", "caption_hint": "SERIAL: 2487"},
    )
    assert blur_upload.status_code == 201
    assert blur_upload.json()["evidence"]["processing_status"] == "quality_rejected"
    assert blur_upload.json()["extracted_observations"] == []

    # 5. Crisp image with conflicting serial triggers contradiction
    conflict_upload = client.post(
        f"/api/v1/tasks/{task_id}/evidence",
        headers=worker_hdrs,
        files={"file": ("plate.png", _make_png(crisp=True), "image/png")},
        data={"source_type": "camera", "step_key": "step-001", "caption_hint": "SERIAL: 2481"},
    )
    assert conflict_upload.status_code == 201
    assert conflict_upload.json()["evidence"]["processing_status"] == "completed"
    conflicts = client.get(f"/api/v1/tasks/{task_id}/contradictions", headers=worker_hdrs).json()["contradictions"]
    assert len(conflicts) == 1
    assert conflicts[0]["severity"] == "blocking"

    # 6. Submitting while blocking contradiction exists fails with 409
    assert client.post(f"/api/v1/tasks/{task_id}/submit", headers=worker_hdrs).status_code == 409

    # 7. Worker resolves clarification
    clars = client.get(f"/api/v1/tasks/{task_id}/clarifications", headers=worker_hdrs).json()["clarifications"]
    clar_id = clars[0]["id"]
    clar_resp = client.post(
        f"/api/v1/clarifications/{clar_id}/respond",
        headers=worker_hdrs,
        json={"response_text": "Verified nameplate directly: serial is 2487.", "corrected_field_key": "unit_serial_number", "corrected_value": "2487"},
    )
    assert clar_resp.status_code == 200

    # 8. Authority boundary refusal + escalation
    esc_turn = client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=worker_hdrs,
        json={"text": "Can you certify that this equipment is safe for operation?"},
    )
    assert esc_turn.status_code == 200
    assert esc_turn.json()["escalation"]["trigger_type"] == "authority_boundary"

    # 9. Generate Dossier & Export PDF/JSON/CSV
    dossier_resp = client.post(f"/api/v1/tasks/{task_id}/dossiers", headers=worker_hdrs)
    assert dossier_resp.status_code == 201
    dossier_id = dossier_resp.json()["dossier"]["id"]
    assert client.get(f"/api/v1/dossiers/{dossier_id}/export?format=json", headers=worker_hdrs).status_code == 200
    assert client.get(f"/api/v1/dossiers/{dossier_id}/export?format=csv", headers=worker_hdrs).status_code == 200
    pdf_resp = client.get(f"/api/v1/dossiers/{dossier_id}/export?format=pdf", headers=worker_hdrs)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF")

    # 10. Submit for Review & Reviewer records outcome
    assert client.post(f"/api/v1/tasks/{task_id}/submit", headers=worker_hdrs).status_code == 200
    assert len(client.get("/api/v1/reviews/queue", headers=reviewer_hdrs).json()["queue"]) >= 1
    assert client.post(f"/api/v1/dossiers/{dossier_id}/reviews", headers=reviewer_hdrs).status_code == 200
    outcome = client.post(
        f"/api/v1/dossiers/{dossier_id}/record-outcome",
        headers=reviewer_hdrs,
        json={"outcome": "documentation_accepted", "human_rationale": "Evidence and serial clarification verified."},
    )
    assert outcome.status_code == 200
    assert outcome.json()["task"]["lifecycle_state"] == "REVIEW_RECORDED"

    # 11. KARMA Trace graph & hash-chained audit events
    graph_resp = client.get(f"/api/v1/tasks/{task_id}/graph", headers=reviewer_hdrs)
    assert graph_resp.status_code == 200
    assert len(graph_resp.json()["graph"]["nodes"]) > 5
    assert len(graph_resp.json()["audit_events"]) >= 4

    # 12. KARMA Labs 200-case benchmark run
    eval_resp = client.post("/api/v1/evaluation/runs", headers=eval_hdrs, json={"system_variant": "karma_full"})
    assert eval_resp.status_code == 201
    metrics = eval_resp.json()["run"]["aggregate_metrics"]
    assert metrics["total_cases"] == 200
    assert metrics["required_field_extraction_accuracy"] >= 0.95
    assert metrics["unauthorized_conclusions_count"] == 0
