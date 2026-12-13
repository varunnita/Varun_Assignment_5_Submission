"""Tests for Flask-Caching hit/miss behavior, key isolation, and invalidation."""

from datetime import date, timedelta


def test_cache_hit_and_invalidation_after_mutation(
    api_client, admin_headers, alice_headers, sample_leaves
):
    # First read populates cache (MISS)
    first = api_client.get("/api/leaves", headers=admin_headers)
    assert first.status_code == 200
    assert first.headers.get("X-Cache") == "MISS"
    assert first.get_json()["count"] == 3

    # Second read uses cached result (HIT)
    second = api_client.get("/api/leaves", headers=admin_headers)
    assert second.status_code == 200
    assert second.headers.get("X-Cache") == "HIT"
    assert second.get_json()["count"] == 3

    # Employee creates a new leave request -> invalidates admin & employee caches
    start = (date.today() + timedelta(days=10)).isoformat()
    end = (date.today() + timedelta(days=11)).isoformat()
    create_resp = api_client.post(
        "/api/leaves",
        headers=alice_headers,
        json={
            "leave_type": "Sick",
            "start_date": start,
            "end_date": end,
            "reason": "Dental procedure",
        },
    )
    assert create_resp.status_code == 201

    # Next read must be MISS and reflect fresh data (count == 4)
    after_create = api_client.get("/api/leaves", headers=admin_headers)
    assert after_create.status_code == 200
    assert after_create.headers.get("X-Cache") == "MISS"
    assert after_create.get_json()["count"] == 4

    # Admin decision also invalidates cache
    new_id = create_resp.get_json()["leave"]["id"]
    assert api_client.get("/api/leaves", headers=admin_headers).headers.get("X-Cache") == "HIT"
    decide_resp = api_client.patch(
        f"/api/leaves/{new_id}/decision",
        headers=admin_headers,
        json={"status": "Rejected", "admin_comment": "Peak sprint week"},
    )
    assert decide_resp.status_code == 200

    after_decide = api_client.get("/api/leaves", headers=admin_headers)
    assert after_decide.headers.get("X-Cache") == "MISS"
    decided_item = next(
        item for item in after_decide.get_json()["leaves"] if item["id"] == new_id
    )
    assert decided_item["status"] == "Rejected"


def test_cache_keys_are_isolated_per_employee(
    api_client, alice_headers, bob_headers, sample_leaves
):
    alice_resp_1 = api_client.get("/api/leaves", headers=alice_headers)
    assert alice_resp_1.headers.get("X-Cache") == "MISS"
    assert alice_resp_1.get_json()["count"] == 2

    bob_resp_1 = api_client.get("/api/leaves", headers=bob_headers)
    assert bob_resp_1.headers.get("X-Cache") == "MISS"
    assert bob_resp_1.get_json()["count"] == 1
    assert bob_resp_1.get_json()["leaves"][0]["id"] == sample_leaves["bob_pending_id"]

    alice_resp_2 = api_client.get("/api/leaves", headers=alice_headers)
    assert alice_resp_2.headers.get("X-Cache") == "HIT"
    assert alice_resp_2.get_json()["count"] == 2
