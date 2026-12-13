"""AJAX proxy routes that forward browser requests to the REST API with session JWT."""

from functools import wraps
from flask import Blueprint, jsonify, make_response, request, session, url_for

from ..services.api_client import call_api

api_proxy_bp = Blueprint("api_proxy", __name__, url_prefix="/api/client")


def api_session_required(fn):
    """Require an active server-side session for AJAX calls."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("access_token") or not session.get("user"):
            return jsonify(
                {
                    "error": "Authentication required.",
                    "redirect": url_for("auth.login_page"),
                }
            ), 401
        return fn(*args, **kwargs)

    return wrapper


def _build_flask_response(api_resp):
    response = make_response(jsonify(api_resp.data), api_resp.status_code)
    for key, val in api_resp.headers.items():
        response.headers[key] = val
    return response


@api_proxy_bp.get("/leaves")
@api_session_required
def list_leaves():
    params = {
        k: v
        for k, v in {
            "status": request.args.get("status", ""),
            "employee_id": request.args.get("employee_id", ""),
            "start_date": request.args.get("start_date", ""),
            "end_date": request.args.get("end_date", ""),
        }.items()
        if v
    }
    return _build_flask_response(call_api("GET", "/api/leaves", params=params))


@api_proxy_bp.get("/leaves/summary")
@api_session_required
def leaves_summary():
    return _build_flask_response(call_api("GET", "/api/leaves/summary"))


@api_proxy_bp.post("/leaves")
@api_session_required
def create_leave():
    payload = request.get_json(silent=True) or {}
    return _build_flask_response(call_api("POST", "/api/leaves", json_body=payload))


@api_proxy_bp.get("/leaves/<int:leave_id>")
@api_session_required
def get_leave(leave_id: int):
    return _build_flask_response(call_api("GET", f"/api/leaves/{leave_id}"))


@api_proxy_bp.put("/leaves/<int:leave_id>")
@api_proxy_bp.patch("/leaves/<int:leave_id>")
@api_session_required
def update_leave(leave_id: int):
    payload = request.get_json(silent=True) or {}
    return _build_flask_response(
        call_api(request.method, f"/api/leaves/{leave_id}", json_body=payload)
    )


@api_proxy_bp.delete("/leaves/<int:leave_id>")
@api_session_required
def delete_leave(leave_id: int):
    return _build_flask_response(call_api("DELETE", f"/api/leaves/{leave_id}"))


@api_proxy_bp.patch("/leaves/<int:leave_id>/decision")
@api_session_required
def decide_leave(leave_id: int):
    payload = request.get_json(silent=True) or {}
    return _build_flask_response(
        call_api("PATCH", f"/api/leaves/{leave_id}/decision", json_body=payload)
    )


@api_proxy_bp.get("/employees")
@api_session_required
def list_employees():
    return _build_flask_response(call_api("GET", "/api/employees"))
