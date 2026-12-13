"""Protected UI page routes for Employee and Admin dashboards."""

import logging
from functools import wraps
from flask import Blueprint, redirect, render_template, session, url_for

from ..services.api_client import call_api

logger = logging.getLogger("client_app")
pages_bp = Blueprint("pages", __name__)


def page_login_required(fn):
    """Ensure the browser has a valid active server-side session before rendering pages."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("access_token") or not session.get("user"):
            return redirect(url_for("auth.login_page"))

        # Verify token validity with API so expired tokens trigger controlled return to login
        me_resp = call_api("GET", "/api/auth/me")
        if me_resp.status_code == 401:
            return redirect(url_for("auth.login_page"))
        if me_resp.status_code == 200 and "user" in me_resp.data:
            session["user"] = me_resp.data["user"]

        return fn(*args, **kwargs)

    return wrapper


@pages_bp.get("/dashboard")
@page_login_required
def employee_dashboard():
    """Render the Employee Leave Dashboard."""
    user = session.get("user", {})
    if user.get("role") == "Admin":
        return redirect(url_for("pages.admin_dashboard"))
    return render_template("employee_dashboard.html", user=user)


@pages_bp.get("/admin")
@page_login_required
def admin_dashboard():
    """Render the Administrator Leave Management Dashboard."""
    user = session.get("user", {})
    if user.get("role") != "Admin":
        logger.warning(
            "Client authorization denied on /admin for user_id=%s role=%s",
            user.get("id"),
            user.get("role"),
        )
        return (
            render_template(
                "error.html",
                code=403,
                title="Access Denied",
                message="You do not have administrator permissions to view this page.",
                back_url=url_for("pages.employee_dashboard"),
            ),
            403,
        )
    return render_template("admin_dashboard.html", user=user)
