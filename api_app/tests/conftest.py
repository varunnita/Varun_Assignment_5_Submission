"""Shared pytest fixtures for the Leave Management REST API test suite."""

import os
import sys
from datetime import date, timedelta
import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from api_app.app import create_app
from api_app.app.extensions import cache, db
from api_app.app.models import Employee, LeaveRequest


@pytest.fixture
def app():
    """Create an isolated API app instance with an in-memory SQLite database."""
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        cache.clear()
        yield application
        cache.clear()
        db.session.remove()
        db.drop_all()


@pytest.fixture
def api_client(app):
    """Return a Flask test client for the REST API."""
    return app.test_client()


@pytest.fixture
def users(app):
    """Seed one Admin and two Employee accounts for isolated testing."""
    with app.app_context():
        admin = Employee(
            full_name="Test Admin",
            email="admin@test.com",
            role="Admin",
            is_active=True,
        )
        admin.set_password("AdminPass123!")

        alice = Employee(
            full_name="Alice Employee",
            email="alice@test.com",
            role="Employee",
            is_active=True,
        )
        alice.set_password("AlicePass123!")

        bob = Employee(
            full_name="Bob Employee",
            email="bob@test.com",
            role="Employee",
            is_active=True,
        )
        bob.set_password("BobPass123!")

        inactive = Employee(
            full_name="Inactive User",
            email="inactive@test.com",
            role="Employee",
            is_active=False,
        )
        inactive.set_password("InactivePass123!")

        db.session.add_all([admin, alice, bob, inactive])
        db.session.commit()

        return {
            "admin": {"id": admin.id, "email": admin.email, "password": "AdminPass123!"},
            "alice": {"id": alice.id, "email": alice.email, "password": "AlicePass123!"},
            "bob": {"id": bob.id, "email": bob.email, "password": "BobPass123!"},
            "inactive": {
                "id": inactive.id,
                "email": inactive.email,
                "password": "InactivePass123!",
            },
        }


def _login_headers(api_client, email: str, password: str) -> dict:
    resp = api_client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers(api_client, users):
    """Authorization headers for the seeded Admin account."""
    return _login_headers(
        api_client, users["admin"]["email"], users["admin"]["password"]
    )


@pytest.fixture
def alice_headers(api_client, users):
    """Authorization headers for Employee Alice."""
    return _login_headers(
        api_client, users["alice"]["email"], users["alice"]["password"]
    )


@pytest.fixture
def bob_headers(api_client, users):
    """Authorization headers for Employee Bob."""
    return _login_headers(
        api_client, users["bob"]["email"], users["bob"]["password"]
    )


@pytest.fixture
def sample_leaves(app, users):
    """Create predictable Pending and Approved leave requests for Alice and Bob."""
    with app.app_context():
        today = date.today()
        alice_pending = LeaveRequest(
            employee_id=users["alice"]["id"],
            leave_type="Annual",
            start_date=today + timedelta(days=3),
            end_date=today + timedelta(days=5),
            reason="Alice planned vacation",
            status="Pending",
        )
        alice_approved = LeaveRequest(
            employee_id=users["alice"]["id"],
            leave_type="Sick",
            start_date=today - timedelta(days=4),
            end_date=today - timedelta(days=3),
            reason="Alice medical rest",
            status="Approved",
            admin_comment="Get well soon",
        )
        bob_pending = LeaveRequest(
            employee_id=users["bob"]["id"],
            leave_type="Casual",
            start_date=today + timedelta(days=7),
            end_date=today + timedelta(days=8),
            reason="Bob personal work",
            status="Pending",
        )
        db.session.add_all([alice_pending, alice_approved, bob_pending])
        db.session.commit()

        return {
            "alice_pending_id": alice_pending.id,
            "alice_approved_id": alice_approved.id,
            "bob_pending_id": bob_pending.id,
        }
