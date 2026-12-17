from tests.conftest import register


def test_register_login_me(client):
    headers = register(client, "Ivan@Example.com")
    me = client.get("/api/v1/me", headers=headers)
    assert me.status_code == 200
    body = me.json()
    assert body["email"] == "ivan@example.com"
    assert body["role"] == "employee"
    assert body["wallet"]["balance"] == 0
    assert "password_hash" not in body

    r = client.post("/api/v1/auth/login", json={"email": "ivan@example.com", "password": "password123"})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"

    assert client.post("/api/v1/auth/refresh", headers=headers).status_code == 200


def test_register_duplicate_and_bad_login(client):
    register(client, "a@example.com")
    r = client.post("/api/v1/auth/register", json={
        "email": "A@example.com", "password": "password123", "first_name": "A", "last_name": "B"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"

    r = client.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "wrong-pass"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_protected_requires_token(client):
    r = client.get("/api/v1/me")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"
    r = client.get("/api/v1/me", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401


def test_patch_me(client, auth):
    r = client.patch("/api/v1/me", headers=auth, json={"first_name": "Пётр"})
    assert r.status_code == 200 and r.json()["first_name"] == "Пётр"
