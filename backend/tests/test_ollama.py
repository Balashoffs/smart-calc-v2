import os
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production")

from unittest.mock import patch, MagicMock
import json


def test_ollama_health_unreachable(client, auth_headers):
    """GET /api/ollama/health returns unreachable when httpx fails."""
    with patch("app.api.ollama.httpx.get", side_effect=Exception("connection refused")):
        resp = client.get("/api/ollama/health", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "unreachable"
    assert data["model_loaded"] is False


def test_ollama_health_ok(client, auth_headers):
    """GET /api/ollama/health returns ok when Ollama responds."""
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"models": [{"name": "llama3:latest"}]}
    with patch("app.api.ollama.httpx.get", return_value=mock_resp):
        resp = client.get("/api/ollama/health", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["model_loaded"] is True  # "llama3" in "llama3:latest"


def test_ollama_extract_missing_name(client, auth_headers):
    """POST /api/ollama/extract without name returns 422."""
    resp = client.post("/api/ollama/extract", json={}, headers=auth_headers)
    assert resp.status_code == 422


def test_ollama_extract_parsed(client, auth_headers):
    """POST /api/ollama/extract returns parsed JSON from LLM response."""
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "response": 'Sure! {"article": "ABC-123", "manufacturer": "Siemens", "type_mark": "3RV20"}'
    }
    with patch("app.api.ollama.httpx.post", return_value=mock_resp):
        resp = client.post("/api/ollama/extract", json={"name": "Выключатель Siemens 3RV20"}, headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["parsed"] is True
    assert data["article"] == "ABC-123"
    assert data["manufacturer"] == "Siemens"


def test_ollama_extract_unparsed(client, auth_headers):
    """POST /api/ollama/extract returns raw_text when LLM response has no JSON."""
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"response": "I cannot determine this information."}
    with patch("app.api.ollama.httpx.post", return_value=mock_resp):
        resp = client.post("/api/ollama/extract", json={"name": "Some Equipment"}, headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["parsed"] is False
    assert "raw_text" in data
