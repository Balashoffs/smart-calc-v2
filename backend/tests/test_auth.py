def test_login_success(client, test_user):
    resp = client.post("/api/auth/login", json={"email": "test@test.com", "password": "password"})
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_login_wrong_password(client, test_user):
    resp = client.post("/api/auth/login", json={"email": "test@test.com", "password": "wrong"})
    assert resp.status_code == 401


def test_protected_route_without_token(client):
    resp = client.get("/api/specs/sessions")
    assert resp.status_code == 401


def test_protected_route_with_token(client, auth_headers):
    resp = client.get("/api/specs/sessions", headers=auth_headers)
    assert resp.status_code == 200
