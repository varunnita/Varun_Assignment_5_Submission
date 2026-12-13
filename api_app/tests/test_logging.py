"""Tests verifying structured security/business logging and secret redaction."""

import logging


def test_logging_records_auth_business_and_denied_events_without_secrets(
    api_client, users, alice_headers, caplog
):
    with caplog.at_level(logging.INFO, logger="api_app"):
        # Failed login (WARNING)
        bad_login = api_client.post(
            "/api/auth/login",
            json={
                "email": users["alice"]["email"],
                "password": "SuperSecretWrongPassword999!",
            },
        )
        assert bad_login.status_code == 401

        # Business activity (INFO)
        create_resp = api_client.post(
            "/api/leaves",
            headers=alice_headers,
            json={
                "leave_type": "Casual",
                "start_date": "2026-12-20",
                "end_date": "2026-12-21",
                "reason": "Logging verification test",
            },
        )
        assert create_resp.status_code == 201
        leave_id = create_resp.get_json()["leave"]["id"]

        # Denied authorization (WARNING)
        denied_resp = api_client.patch(
            f"/api/leaves/{leave_id}/decision",
            headers=alice_headers,
            json={"status": "Approved"},
        )
        assert denied_resp.status_code == 403

    combined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "Authentication failed" in combined_logs
    assert "Leave request created" in combined_logs
    assert "Authorization denied" in combined_logs
    assert "SuperSecretWrongPassword999!" not in combined_logs
    assert alice_headers["Authorization"] not in combined_logs
