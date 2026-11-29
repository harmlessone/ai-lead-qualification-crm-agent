import hashlib
import hmac
import json

from fastapi.testclient import TestClient

from lead_agent.api import create_app
from lead_agent.config import Settings


def client(tmp_path, **overrides):
    values = {
        "environment": "test",
        "database_path": str(tmp_path / "api.db"),
        "api_key": "a" * 32,
        "webhook_secret": "secret" * 6,
        "identity_key": "identity" * 5,
    } | overrides
    return TestClient(create_app(Settings(**values)))


def lead_payload(**overrides):
    return {
        "event_id": "EVENT-1",
        "lead_id": "LEAD-1",
        "full_name": "Ada Example",
        "company": "Example Logistics",
        "source": "website",
        "email": "ada@example.com",
        "pain_points": ["Manual routing", "Slow replies"],
        "budget": "5000",
        "timeline_days": 14,
        "requested_demo": True,
        "consent": "granted",
    } | overrides


def auth():
    return {"X-API-Key": "a" * 32}


def create_lead(api, **overrides):
    return api.post("/leads", headers=auth(), json=lead_payload(**overrides))


def test_health_and_security_headers(tmp_path):
    response = client(tmp_path).get("/health/live")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["x-request-id"]
    assert client(tmp_path / "ready").get("/health/ready").json() == {"status": "ready"}


def test_authentication(tmp_path):
    response = client(tmp_path).post("/leads", json=lead_payload())
    assert response.status_code == 401


def test_create_get_and_duplicate(tmp_path):
    api = client(tmp_path)
    created = create_lead(api)
    assert created.status_code == 201
    assert created.json()["tier"] == "hot"
    assert created.json()["status"] == "routed"
    assert not created.json()["duplicate"]
    fetched = api.get("/leads/LEAD-1", headers=auth())
    assert fetched.status_code == 200
    assert fetched.json()["event_count"] == 3
    duplicate = create_lead(api)
    assert duplicate.json()["duplicate"]
    assert api.get("/leads/missing", headers=auth()).status_code == 404


def test_qualify_consent_opt_out_and_review(tmp_path):
    api = client(tmp_path)
    create_lead(api, consent="unknown")
    qualified = api.post("/leads/LEAD-1/qualify", headers=auth(), json={"event_id": "EVENT-2"})
    assert qualified.status_code == 200
    consent = api.post("/leads/LEAD-1/consent", headers=auth(), json={"event_id": "EVENT-3"})
    assert consent.json()["consent"] == "granted"
    review = api.post(
        "/leads/LEAD-1/review",
        headers=auth(),
        json={"event_id": "EVENT-4", "tier": "warm", "assigned_owner": "Sales Team"},
    )
    assert review.json()["assigned_owner"] == "Sales Team"
    opted_out = api.post("/leads/LEAD-1/opt-out", headers=auth(), json={"event_id": "EVENT-5"})
    assert opted_out.json()["status"] == "suppressed"


def test_follow_up_run(tmp_path):
    api = client(tmp_path)
    create_lead(api)
    response = api.post("/follow-ups/run", params={"today": "2026-01-01"}, headers=auth())
    assert response.json() == {"sent": 1, "escalated": 0, "skipped": 0}


def test_signed_webhook(tmp_path):
    api = client(tmp_path)
    body = json.dumps(lead_payload(), separators=(",", ":")).encode()
    digest = hmac.new(("secret" * 6).encode(), body, hashlib.sha256).hexdigest()
    response = api.post(
        "/webhooks/leads",
        content=body,
        headers={"Content-Type": "application/json", "X-Signature": f"sha256={digest}"},
    )
    assert response.status_code == 202
    assert response.json()["tier"] == "hot"


def test_webhook_rejects_signature_and_payload(tmp_path):
    api = client(tmp_path)
    assert (
        api.post("/webhooks/leads", content=b"{}", headers={"X-Signature": "sha256=bad"}).status_code == 401
    )
    body = b'{"bad":true}'
    digest = hmac.new(("secret" * 6).encode(), body, hashlib.sha256).hexdigest()
    response = api.post("/webhooks/leads", content=body, headers={"X-Signature": f"sha256={digest}"})
    assert response.status_code == 422


def test_invalid_budget_and_contact(tmp_path):
    api = client(tmp_path)
    assert create_lead(api, budget="NaN").status_code == 422
    assert create_lead(api, event_id="EVENT-2", lead_id="LEAD-2", email=None, phone=None).status_code == 422


def test_duplicate_contact_with_new_event(tmp_path):
    api = client(tmp_path)
    create_lead(api)
    response = create_lead(api, event_id="EVENT-2", lead_id="LEAD-2")
    assert response.status_code == 201
    assert response.json()["duplicate"]
    assert response.json()["lead_id"] == "LEAD-1"


def test_request_size_and_rate_limit(tmp_path):
    api = client(tmp_path, max_request_bytes=1024)
    response = api.post(
        "/leads",
        content=b"x" * 1025,
        headers={"Content-Length": "1025", "X-API-Key": "a" * 32},
    )
    assert response.status_code == 413
    limited = client(tmp_path / "rate", rate_limit_per_minute=1)
    assert limited.get("/health/live").status_code == 200
    assert limited.get("/health/live").status_code == 429


def test_unknown_lead_actions(tmp_path):
    api = client(tmp_path)
    for path in ("qualify", "consent", "opt-out"):
        response = api.post(f"/leads/missing/{path}", headers=auth(), json={"event_id": f"EVENT-{path}"})
        assert response.status_code == 404


def test_invalid_review_owner(tmp_path):
    api = client(tmp_path)
    create_lead(api)
    response = api.post(
        "/leads/LEAD-1/review",
        headers=auth(),
        json={"event_id": "EVENT-2", "tier": "warm", "assigned_owner": ""},
    )
    assert response.status_code == 422
