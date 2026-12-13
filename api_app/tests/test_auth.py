"""Tests for API authentication and JWT identity endpoints."""


def test_valid_login_returns_token_and_safe_user(api_client, users):
    resp = api_client.post(
        "/api/auth/login",
        json={
            "email": users["alice"]["email"],
            "password": users["alice"]["password"],
        },
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert "access_token" in body
    assert body["token_type"] == "Bearer"
    assert body["user"]["email"] == users["alice"]["email"]
    assert body["user"]["role"] == "Employee"
    assert "password_hash" not in body["user"]


def test_invalid_password_is_rejected(api_client, users):
    resp = api_client.post(
        "/api/auth/login",
        json={
            "email": users["alice"]["email"],
            "password": "WrongPassword!",
        },
    )
    assert resp.status_code == 401
    body = resp.get_json()
    assert "access_token" not in body
    assert "Invalid email or password" in body["error"]


def test_inactive_user_cannot_login(api_client, users):
    resp = api_client.post(
        "/api/auth/login",
        json={
            "email": users["inactive"]["email"],
            "password": users["inactive"]["password"],
        },
    )
    assert resp.status_code == 401
    assert "inactive" in resp.get_json()["error"].lower()


def test_auth_me_requires_token_and_returns_profile(api_client, alice_headers):
    unauth = api_client.get("/api/auth/me")
    assert unauth.status_code == 401

    auth = api_client.get("/api/auth/me", headers=alice_headers)
    assert auth.status_code == 200
    assert auth.get_json()["user"]["email"] == "alice@test.com"
