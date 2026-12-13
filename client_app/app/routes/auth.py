"""Authentication routes for the Flask Client Application."""

import logging
from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for

from ..services.api_client import call_api

logger = logging.getLogger("client_app")
auth_bp = Blueprint("auth", __name__)


def _redirect_for_role(role: str | None) -> str:
    if role == "Admin":
        return url_for("pages.admin_dashboard")
    return url_for("pages.employee_dashboard")


@auth_bp.get("/")
def index():
    """Redirect authenticated users to their dashboard or unauthenticated users to login."""
    user = session.get("user")
    if session.get("access_token") and user:
        return redirect(_redirect_for_role(user.get("role")))
    return redirect(url_for("auth.login_page"))


@auth_bp.get("/login")
def login_page():
    """Render the login screen."""
    user = session.get("user")
    if session.get("access_token") and user:
        return redirect(_redirect_for_role(user.get("role")))
    return render_template("login.html")


@auth_bp.post("/auth/login")
def login_submit():
    """Authenticate via the REST API and store the JWT server-side in Flask session."""
    payload = request.get_json(silent=True)
    if payload is None:
        payload = {
            "email": request.form.get("email", ""),
            "password": request.form.get("password", ""),
        }

    email = (payload.get("email") or "").strip()
    password = payload.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    api_resp = call_api(
        "POST",
        "/api/auth/login",
        json_body={"email": email, "password": password},
        include_auth=False,
    )

    if api_resp.status_code != 200:
        logger.warning("Client login failed for email=%s status=%s", email, api_resp.status_code)
        return jsonify({"error": api_resp.data.get("error", "Invalid credentials.")}), api_resp.status_code

    token = api_resp.data.get("access_token")
    user = api_resp.data.get("user")
    if not token or not user:
        logger.error("API login response missing expected token or user fields")
        return jsonify({"error": "Unexpected authentication response."}), 502

    session.clear()
    session["access_token"] = token
    session["user"] = user
    session.permanent = True

    logger.info("Client session established for user_id=%s role=%s", user.get("id"), user.get("role"))
    return jsonify(
        {
            "message": "Login successful.",
            "user": user,
            "redirect": _redirect_for_role(user.get("role")),
        }
    ), 200


@auth_bp.post("/auth/logout")
def logout_ajax():
    """Clear the server-side Flask session via AJAX."""
    user = session.get("user") or {}
    logger.info("Client logout for user_id=%s", user.get("id"))
    session.clear()
    return jsonify({"message": "Logged out successfully.", "redirect": url_for("auth.login_page")}), 200


@auth_bp.get("/logout")
def logout_redirect():
    """Clear the server-side session and redirect to the login page."""
    user = session.get("user") or {}
    logger.info("Client logout redirect for user_id=%s", user.get("id"))
    session.clear()
    return redirect(url_for("auth.login_page"))
