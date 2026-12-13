"""Server-side HTTP client for communicating with the REST API."""

import logging
from dataclasses import dataclass
import requests
from flask import current_app, session

logger = logging.getLogger("client_app")


@dataclass
class ApiResponse:
    """Normalized response returned from the REST API."""

    status_code: int
    data: dict
    headers: dict


def _perform_request(
    method: str,
    url: str,
    *,
    headers: dict,
    json: dict | None = None,
    params: dict | None = None,
):
    """Execute an HTTP call using a configurable transport (real requests or test bridge)."""
    transport = current_app.extensions.get("api_transport")
    if transport is not None:
        return transport(method, url, headers=headers, json=json, params=params)

    return requests.request(
        method=method,
        url=url,
        headers=headers,
        json=json,
        params=params,
        timeout=10,
    )


def call_api(
    method: str,
    path: str,
    *,
    json_body: dict | None = None,
    params: dict | None = None,
    include_auth: bool = True,
) -> ApiResponse:
    """Call the backend REST API server-side, attaching the session JWT if required."""
    base_url = current_app.config["API_BASE_URL"]
    url = f"{base_url}{path}"
    headers = {"Accept": "application/json"}

    if include_auth:
        token = session.get("access_token")
        if not token:
            return ApiResponse(
                status_code=401,
                data={"error": "Authentication required.", "redirect": "/login"},
                headers={},
            )
        headers["Authorization"] = f"Bearer {token}"

    try:
        resp = _perform_request(
            method,
            url,
            headers=headers,
            json=json_body,
            params=params,
        )
    except requests.RequestException as exc:
        logger.error("API connection error on %s %s: %s", method, path, type(exc).__name__)
        return ApiResponse(
            status_code=503,
            data={"error": "Leave Management API is currently unavailable."},
            headers={},
        )

    try:
        payload = resp.json()
    except ValueError:
        payload = {"error": "Invalid response received from API."}

    resp_headers = {}
    if "X-Cache" in resp.headers:
        resp_headers["X-Cache"] = resp.headers["X-Cache"]

    if resp.status_code == 401 and include_auth:
        user = session.get("user") or {}
        logger.warning(
            "API returned 401; clearing client session for user_id=%s",
            user.get("id"),
        )
        session.clear()
        payload = {
            "error": payload.get("error", "Session expired. Please log in again."),
            "redirect": "/login",
        }

    return ApiResponse(status_code=resp.status_code, data=payload, headers=resp_headers)
