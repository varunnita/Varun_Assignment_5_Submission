"""Shared pytest fixtures for the Flask Client Application test suite."""

import os
import re
import sys
from urllib.parse import urlsplit
import pytest

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from api_app.app import create_app as create_api_app
from api_app.app.extensions import cache as api_cache, db as api_db
from api_app.app.models import Employee
from client_app.app import create_app as create_client_app


class _TestClientResponseAdapter:
    """Adapter presenting a Flask test_client response like a requests.Response."""

    def __init__(self, flask_resp):
        self.status_code = flask_resp.status_code
        self.headers = flask_resp.headers
        self._flask_resp = flask_resp

    def json(self):
        data = self._flask_resp.get_json(silent=True)
        if data is None:
            raise ValueError("Response body is not valid JSON")
        return data


@pytest.fixture
def integrated_apps():
    """Spin up isolated API and Client Flask apps wired together in-process."""
    api_app = create_api_app("testing")
    client_app = create_client_app("testing")

    with api_app.app_context():
        api_db.create_all()
        api_cache.clear()

        admin = Employee(
            full_name="Client Test Admin",
            email="admin@company.com",
            role="Admin",
            is_active=True,
        )
        admin.set_password("AdminPass123!")

        alice = Employee(
            full_name="Alice Johnson",
            email="alice@company.com",
            role="Employee",
            is_active=True,
        )
        alice.set_password("AlicePass123!")

        api_db.session.add_all([admin, alice])
        api_db.session.commit()

        api_test_client = api_app.test_client()

        def bridge_transport(method, url, *, headers=None, json=None, params=None):
            parsed = urlsplit(url)
            flask_resp = api_test_client.open(
                path=parsed.path,
                method=method,
                headers=headers or {},
                json=json,
                query_string=params or {},
            )
            return _TestClientResponseAdapter(flask_resp)

        client_app.extensions["api_transport"] = bridge_transport

        yield {
            "api_app": api_app,
            "client_app": client_app,
            "admin_email": "admin@company.com",
            "admin_password": "AdminPass123!",
            "alice_email": "alice@company.com",
            "alice_password": "AlicePass123!",
        }

        api_cache.clear()
        api_db.session.remove()
        api_db.drop_all()


@pytest.fixture
def client(integrated_apps):
    """Flask test client for the Client Application."""
    return integrated_apps["client_app"].test_client()


def extract_csrf_token(html_text: str) -> str:
    """Extract the CSRF token from the rendered meta tag in HTML."""
    match = re.search(
        r'<meta\s+name="csrf-token"\s+content="([^"]+)"',
        html_text,
    )
    assert match is not None, "CSRF meta tag not found in HTML response"
    return match.group(1)
