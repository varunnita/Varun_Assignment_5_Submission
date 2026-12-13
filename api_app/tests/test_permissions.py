"""Tests for role-based authorization, ownership enforcement, and status rules."""

from api_app.app.extensions import db
from api_app.app.models import LeaveRequest


def test_employee_sees_only_own_requests_and_cannot_access_other_by_id(
    api_client, alice_headers, sample_leaves
):
    list_resp = api_client.get("/api/leaves", headers=alice_headers)
    assert list_resp.status_code == 200
    returned_ids = {item["id"] for item in list_resp.get_json()["leaves"]}
    assert sample_leaves["bob_pending_id"] not in returned_ids

    other_resp = api_client.get(
        f"/api/leaves/{sample_leaves['bob_pending_id']}",
        headers=alice_headers,
    )
    assert other_resp.status_code == 403


def test_employee_cannot_edit_or_delete_another_employees_request(
    app, api_client, alice_headers, sample_leaves
):
    bob_id = sample_leaves["bob_pending_id"]

    patch_resp = api_client.patch(
        f"/api/leaves/{bob_id}",
        headers=alice_headers,
        json={"reason": "Tampering with Bob's leave"},
    )
    assert patch_resp.status_code == 403

    delete_resp = api_client.delete(
        f"/api/leaves/{bob_id}",
        headers=alice_headers,
    )
    assert delete_resp.status_code == 403

    with app.app_context():
        bob_leave = db.session.get(LeaveRequest, bob_id)
        assert bob_leave is not None
        assert bob_leave.reason == "Bob personal work"


def test_employee_cannot_approve_or_reject_any_request(
    app, api_client, alice_headers, sample_leaves
):
    leave_id = sample_leaves["alice_pending_id"]
    resp = api_client.patch(
        f"/api/leaves/{leave_id}/decision",
        headers=alice_headers,
        json={"status": "Approved", "admin_comment": "Self-approved"},
    )
    assert resp.status_code == 403

    with app.app_context():
        stored = db.session.get(LeaveRequest, leave_id)
        assert stored.status == "Pending"
        assert stored.admin_comment is None


def test_employee_cannot_craft_status_or_admin_comment_on_create_or_update(
    app, api_client, alice_headers, sample_leaves
):
    create_resp = api_client.post(
        "/api/leaves",
        headers=alice_headers,
        json={
            "leave_type": "Annual",
            "start_date": "2026-12-22",
            "end_date": "2026-12-23",
            "reason": "Holiday trip",
            "status": "Approved",
        },
    )
    assert create_resp.status_code == 403

    leave_id = sample_leaves["alice_pending_id"]
    update_resp = api_client.patch(
        f"/api/leaves/{leave_id}",
        headers=alice_headers,
        json={"status": "Approved", "admin_comment": "Injected comment"},
    )
    assert update_resp.status_code == 403

    with app.app_context():
        stored = db.session.get(LeaveRequest, leave_id)
        assert stored.status == "Pending"
        assert stored.admin_comment is None


def test_admin_can_view_all_and_approve_or_reject_pending_request(
    app, api_client, admin_headers, sample_leaves
):
    all_resp = api_client.get("/api/leaves", headers=admin_headers)
    assert all_resp.status_code == 200
    assert all_resp.get_json()["count"] == 3

    target_id = sample_leaves["bob_pending_id"]
    decide_resp = api_client.patch(
        f"/api/leaves/{target_id}/decision",
        headers=admin_headers,
        json={"status": "Approved", "admin_comment": "Coverage confirmed."},
    )
    assert decide_resp.status_code == 200
    updated = decide_resp.get_json()["leave"]
    assert updated["status"] == "Approved"
    assert updated["admin_comment"] == "Coverage confirmed."

    with app.app_context():
        stored = db.session.get(LeaveRequest, target_id)
        assert stored.status == "Approved"
        assert stored.admin_comment == "Coverage confirmed."


def test_admin_cannot_override_already_decided_request(
    app, api_client, admin_headers, sample_leaves
):
    approved_id = sample_leaves["alice_approved_id"]
    resp = api_client.patch(
        f"/api/leaves/{approved_id}/decision",
        headers=admin_headers,
        json={"status": "Rejected", "admin_comment": "Changing mind"},
    )
    assert resp.status_code == 400

    with app.app_context():
        stored = db.session.get(LeaveRequest, approved_id)
        assert stored.status == "Approved"


def test_admin_cannot_submit_employee_leave_request(api_client, admin_headers):
    resp = api_client.post(
        "/api/leaves",
        headers=admin_headers,
        json={
            "leave_type": "Casual",
            "start_date": "2026-12-20",
            "end_date": "2026-12-21",
            "reason": "Admin trying to post leave",
        },
    )
    assert resp.status_code == 403
