from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.store import store


@pytest.fixture
def client(tmp_path):
    store.db_path = str(tmp_path / "test_sec.db")
    store.storage_dir = tmp_path / "storage"
    with TestClient(app) as c:
        yield c


def _login(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/demo-session", json={"email": email})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_cross_organization_idor_blocked(client: TestClient):
    worker_hdrs = _login(client, "worker@karma-demo.local")
    other_org_hdrs = _login(client, "other-org@karma-demo.local")
    task_id = client.get("/api/v1/tasks", headers=worker_hdrs).json()["tasks"][0]["id"]

    # Isolated tenant user must get 404 on demo org task
    resp = client.get(f"/api/v1/tasks/{task_id}", headers=other_org_hdrs)
    assert resp.status_code == 404


def test_worker_cannot_publish_protocol_or_record_review_outcome(client: TestClient):
    worker_hdrs = _login(client, "worker@karma-demo.local")
    assert client.post("/api/v1/protocol-versions/30000000-0000-4000-8000-000000000002/publish", headers=worker_hdrs).status_code == 403
    assert client.post("/api/v1/dossiers/fake-id/record-outcome", headers=worker_hdrs, json={"outcome": "documentation_accepted", "human_rationale": "Bypass attempt"}).status_code == 403
    assert client.get("/api/v1/reviews/queue", headers=worker_hdrs).status_code == 403


def test_unauthenticated_and_invalid_signed_url_blocked(client: TestClient):
    assert client.get("/api/v1/tasks").status_code == 401
    assert client.get("/api/v1/evidence/blob/invalid.jwt.token").status_code == 403
