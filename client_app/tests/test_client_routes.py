"""Integration tests for Flask Client routes, sessions, CSRF, and AJAX proxies."""

import re
from datetime import date, timedelta


def extract_csrf_token(html_text: str) -> str:
    """Extract the CSRF token from the rendered meta tag in HTML."""
    match = re.search(
        r'<meta\s+name="csrf-token"\s+content="([^"]+)"',
        html_text,
    )
    assert match is not None, "CSRF meta tag not found in HTML response"
    return match.group(1)


def _login_via_client(client, email: str, password: str):
    login_page = client.get("/login")
    assert login_page.status_code == 200
    csrf_token = extract_csrf_token(login_page.get_data(as_text=True))
    resp = client.post(
        "/auth/login",
        headers={"X-CSRFToken": csrf_token},
        json={"email": email, "password": password},
    )
    if resp.status_code == 200:
        # Fetch the post-login dashboard so we get the fresh session's CSRF token
        redirect_target = resp.get_json().get("redirect", "/dashboard")
        dash = client.get(redirect_target)
        if dash.status_code == 200:
            csrf_token = extract_csrf_token(dash.get_data(as_text=True))
    return resp, csrf_token


def test_unauthenticated_protected_routes_redirect_or_deny(client):
    dash_resp = client.get("/dashboard")
    assert dash_resp.status_code == 302
    assert "/login" in dash_resp.headers["Location"]

    admin_resp = client.get("/admin")
    assert admin_resp.status_code == 302
    assert "/login" in admin_resp.headers["Location"]

    proxy_resp = client.get("/api/client/leaves")
    assert proxy_resp.status_code == 401


def test_client_login_stores_token_server_side_and_omits_from_response(
    client, integrated_apps
):
    resp, _ = _login_via_client(
        client,
        integrated_apps["alice_email"],
        integrated_apps["alice_password"],
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert "access_token" not in body
    assert body["user"]["email"] == integrated_apps["alice_email"]
    assert body["redirect"] == "/dashboard"

    with client.session_transaction() as sess:
        assert "access_token" in sess
        assert sess["user"]["role"] == "Employee"

    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert b"My Leave Dashboard" in dash.data


def test_client_invalid_login_does_not_create_session(client, integrated_apps):
    resp, _ = _login_via_client(
        client,
        integrated_apps["alice_email"],
        "WrongPassword!",
    )
    assert resp.status_code == 401
    assert "Invalid email or password" in resp.get_json()["error"]

    with client.session_transaction() as sess:
        assert "access_token" not in sess


def test_authenticated_employee_ajax_proxy_and_role_boundary(client, integrated_apps):
    login_resp, csrf_token = _login_via_client(
        client,
        integrated_apps["alice_email"],
        integrated_apps["alice_password"],
    )
    assert login_resp.status_code == 200

    # Employee cannot access Admin page
    admin_page = client.get("/admin")
    assert admin_page.status_code == 403

    # Employee creates a leave request through client AJAX proxy
    start = (date.today() + timedelta(days=5)).isoformat()
    end = (date.today() + timedelta(days=6)).isoformat()
    create_resp = client.post(
        "/api/client/leaves",
        headers={"X-CSRFToken": csrf_token},
        json={
            "leave_type": "Casual",
            "start_date": start,
            "end_date": end,
            "reason": "Family event via client proxy",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.get_json()["leave"]
    assert created["status"] == "Pending"

    list_resp = client.get("/api/client/leaves")
    assert list_resp.status_code == 200
    assert list_resp.get_json()["count"] == 1


def test_csrf_protection_blocks_mutating_request_without_token(client, integrated_apps):
    login_resp, _ = _login_via_client(
        client,
        integrated_apps["alice_email"],
        integrated_apps["alice_password"],
    )
    assert login_resp.status_code == 200

    resp = client.post(
        "/api/client/leaves",
        json={
            "leave_type": "Sick",
            "start_date": "2026-12-20",
            "end_date": "2026-12-20",
            "reason": "Missing CSRF header",
        },
    )
    assert resp.status_code == 400
    assert "Security token" in resp.get_json()["error"]


def test_logout_clears_session_and_blocks_protected_routes(client, integrated_apps):
    login_resp, csrf_token = _login_via_client(
        client,
        integrated_apps["alice_email"],
        integrated_apps["alice_password"],
    )
    assert login_resp.status_code == 200

    logout_resp = client.post(
        "/auth/logout",
        headers={"X-CSRFToken": csrf_token},
        json={},
    )
    assert logout_resp.status_code == 200

    with client.session_transaction() as sess:
        assert "access_token" not in sess
        assert "user" not in sess

    after_logout = client.get("/dashboard")
    assert after_logout.status_code == 302
    assert "/login" in after_logout.headers["Location"]


def test_expired_or_invalid_api_token_clears_session_and_returns_login_redirect(
    client, integrated_apps
):
    login_resp, _ = _login_via_client(
        client,
        integrated_apps["alice_email"],
        integrated_apps["alice_password"],
    )
    assert login_resp.status_code == 200

    # Simulate an expired or tampered JWT stored in the server-side session
    with client.session_transaction() as sess:
        sess["access_token"] = "tampered.invalid.jwt"

    proxy_resp = client.get("/api/client/leaves")
    assert proxy_resp.status_code == 401
    assert proxy_resp.get_json()["redirect"] == "/login"

    with client.session_transaction() as sess:
        assert "access_token" not in sess
