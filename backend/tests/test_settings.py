import os
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production")

from fastapi.testclient import TestClient
from app import models


def test_get_settings_defaults(client, auth_headers, db):
    """GET /api/settings returns defaults when no UserSettings row exists."""
    resp = client.get("/api/settings", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["ollama_url"] == "http://localhost"
    assert data["ollama_port"] == 11434
    assert data["ollama_model"] == "llama3"


def test_update_and_get_settings(client, auth_headers, db):
    """PUT /api/settings persists changes; GET returns updated values."""
    resp = client.put(
        "/api/settings",
        json={"ollama_url": "http://192.168.1.10", "ollama_port": 11435, "ollama_model": "mistral"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ollama_url"] == "http://192.168.1.10"
    assert data["ollama_port"] == 11435
    assert data["ollama_model"] == "mistral"

    resp2 = client.get("/api/settings", headers=auth_headers)
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert data2["ollama_url"] == "http://192.168.1.10"
    assert data2["ollama_port"] == 11435
    assert data2["ollama_model"] == "mistral"


def test_update_settings_partial(client, auth_headers, db, test_user):
    """PUT /api/settings with partial body updates only supplied fields."""
    client.put("/api/settings", json={"ollama_model": "phi3"}, headers=auth_headers)

    # Verify DB row was actually created
    from app import models
    db.expire_all()
    row = db.get(models.UserSettings, test_user.id)
    assert row is not None
    assert row.ollama_model == "phi3"
    assert row.ollama_url == "http://localhost"  # default preserved

    # Also verify via API
    resp = client.get("/api/settings", headers=auth_headers)
    data = resp.json()
    assert data["ollama_model"] == "phi3"
    assert data["ollama_url"] == "http://localhost"  # default preserved
