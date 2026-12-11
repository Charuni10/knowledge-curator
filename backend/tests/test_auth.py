import pytest


@pytest.fixture
def register_payload():
    return {
        "email": "jane@example.com",
        "password": "supersecret123",
        "first_name": "Jane",
        "last_name": "Doe",
    }


async def test_register_creates_user(client, register_payload):
    resp = await client.post("/api/v1/auth/register", json=register_payload)

    assert resp.status_code == 201
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["email"] == register_payload["email"]
    assert "password" not in body["data"]


async def test_register_rejects_duplicate_email(client, register_payload):
    await client.post("/api/v1/auth/register", json=register_payload)
    resp = await client.post("/api/v1/auth/register", json=register_payload)

    assert resp.status_code == 400
    assert resp.json()["code"] == "AUTH_003"


async def test_login_returns_tokens(client, register_payload):
    await client.post("/api/v1/auth/register", json=register_payload)

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": register_payload["email"], "password": register_payload["password"]},
    )

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["user"]["email"] == register_payload["email"]
    assert data["tokens"]["access_token"]
    assert data["tokens"]["refresh_token"]


async def test_login_rejects_wrong_password(client, register_payload):
    await client.post("/api/v1/auth/register", json=register_payload)

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": register_payload["email"], "password": "wrong-password"},
    )

    assert resp.status_code == 400
    assert resp.json()["code"] == "AUTH_004"


async def test_me_requires_valid_token(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


async def test_me_returns_current_user(client, register_payload):
    await client.post("/api/v1/auth/register", json=register_payload)
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": register_payload["email"], "password": register_payload["password"]},
    )
    access_token = login_resp.json()["data"]["tokens"]["access_token"]

    resp = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"}
    )

    assert resp.status_code == 200
    assert resp.json()["data"]["email"] == register_payload["email"]


async def test_refresh_issues_new_access_token(client, register_payload):
    await client.post("/api/v1/auth/register", json=register_payload)
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": register_payload["email"], "password": register_payload["password"]},
    )
    refresh_token = login_resp.json()["data"]["tokens"]["refresh_token"]

    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})

    assert resp.status_code == 200
    assert resp.json()["data"]["access_token"]


async def test_refresh_rejects_access_token(client, register_payload):
    await client.post("/api/v1/auth/register", json=register_payload)
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": register_payload["email"], "password": register_payload["password"]},
    )
    access_token = login_resp.json()["data"]["tokens"]["access_token"]

    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": access_token})

    assert resp.status_code == 401


async def test_logout_blacklists_token(client, register_payload):
    await client.post("/api/v1/auth/register", json=register_payload)
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": register_payload["email"], "password": register_payload["password"]},
    )
    access_token = login_resp.json()["data"]["tokens"]["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    logout_resp = await client.post("/api/v1/auth/logout", headers=headers)
    assert logout_resp.status_code == 200

    me_resp = await client.get("/api/v1/auth/me", headers=headers)
    assert me_resp.status_code == 401
