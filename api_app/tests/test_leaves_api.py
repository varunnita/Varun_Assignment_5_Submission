"""Tests for leave request CRUD, ORM relationships, and server-side validation."""

from datetime import date, timedelta
from api_app.app.extensions import db
from api_app.app.models import Employee, LeaveRequest


def test_create_leave_request_and_verify_orm_relationship(
    app, api_client, users, alice_headers
):
    start = (date.today() + timedelta(days=2)).isoformat()
    end = (date.today() + timedelta(days=4)).isoformat()

    resp = api_client.post(
        "/api/leaves",
        headers=alice_headers,
        json={
            "leave_type": "Casual",
            "start_date": start,
            "end_date": end,
            "reason": "Attending family ceremony",
        },
    )
    assert resp.status_code == 201
    data = resp.get_json()["leave"]
    assert data["status"] == "Pending"
    assert data["leave_type"] == "Casual"
    assert data["employee_id"] == users["alice"]["id"]

    with app.app_context():
        alice = db.session.get(Employee, users["alice"]["id"])
        assert len(alice.leave_requests) == 1
        assert alice.leave_requests[0].id == data["id"]
        assert alice.leave_requests[0].employee.email == "alice@test.com"


def test_list_leaves_returns_created_requests(api_client, alice_headers, sample_leaves):
    resp = api_client.get("/api/leaves", headers=alice_headers)
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["count"] == 2
    ids = {item["id"] for item in body["leaves"]}
    assert ids == {sample_leaves["alice_pending_id"], sample_leaves["alice_approved_id"]}


def test_reject_missing_required_fields(api_client, alice_headers):
    resp = api_client.post(
        "/api/leaves",
        headers=alice_headers,
        json={"leave_type": "Sick", "start_date": "2026-12-20"},
    )
    assert resp.status_code == 400
    assert "error" in resp.get_json()


def test_reject_end_date_before_start_date(api_client, alice_headers):
    resp = api_client.post(
        "/api/leaves",
        headers=alice_headers,
        json={
            "leave_type": "Casual",
            "start_date": "2026-12-20",
            "end_date": "2026-12-18",
            "reason": "Personal work",
        },
    )
    assert resp.status_code == 400
    assert "end_date" in resp.get_json()["error"]


def test_reject_invalid_leave_type(api_client, alice_headers):
    resp = api_client.post(
        "/api/leaves",
        headers=alice_headers,
        json={
            "leave_type": "SabbaticalXYZ",
            "start_date": "2026-12-20",
            "end_date": "2026-12-21",
            "reason": "Extended travel",
        },
    )
    assert resp.status_code == 400
    assert "leave_type" in resp.get_json()["error"]


def test_owner_can_update_and_cancel_pending_request(
    app, api_client, alice_headers, sample_leaves
):
    leave_id = sample_leaves["alice_pending_id"]
    update_resp = api_client.patch(
        f"/api/leaves/{leave_id}",
        headers=alice_headers,
        json={"reason": "Updated travel plan"},
    )
    assert update_resp.status_code == 200
    assert update_resp.get_json()["leave"]["reason"] == "Updated travel plan"

    delete_resp = api_client.delete(
        f"/api/leaves/{leave_id}",
        headers=alice_headers,
    )
    assert delete_resp.status_code == 200

    with app.app_context():
        assert db.session.get(LeaveRequest, leave_id) is None


def test_owner_cannot_modify_or_cancel_decided_request(
    app, api_client, alice_headers, sample_leaves
):
    approved_id = sample_leaves["alice_approved_id"]

    patch_resp = api_client.patch(
        f"/api/leaves/{approved_id}",
        headers=alice_headers,
        json={"reason": "Trying to edit approved request"},
    )
    assert patch_resp.status_code == 400

    del_resp = api_client.delete(
        f"/api/leaves/{approved_id}",
        headers=alice_headers,
    )
    assert del_resp.status_code == 400

    with app.app_context():
        stored = db.session.get(LeaveRequest, approved_id)
        assert stored is not None
        assert stored.status == "Approved"
