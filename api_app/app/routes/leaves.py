"""Leave request CRUD and decision endpoints."""

from flask import Blueprint, g, jsonify, make_response, request

from ..services.leave_service import (
    create_leave,
    decide_leave,
    delete_leave,
    get_leave,
    get_leave_summary,
    list_leaves,
    update_leave,
)
from ..utils.decorators import auth_required, role_required

leaves_bp = Blueprint("leaves", __name__, url_prefix="/api/leaves")


@leaves_bp.get("")
@auth_required
def get_leaves():
    """List leave requests scoped by role with optional filters and caching."""
    filters = {
        "status": request.args.get("status", ""),
        "employee_id": request.args.get("employee_id", ""),
        "start_date": request.args.get("start_date", ""),
        "end_date": request.args.get("end_date", ""),
    }
    leaves, cache_hit = list_leaves(g.current_user, filters)
    response = make_response(
        jsonify({"leaves": leaves, "count": len(leaves)}),
        200,
    )
    response.headers["X-Cache"] = "HIT" if cache_hit else "MISS"
    return response


@leaves_bp.get("/summary")
@auth_required
def summary():
    """Return leave status summary counts scoped by role with caching."""
    data, cache_hit = get_leave_summary(g.current_user)
    response = make_response(jsonify({"summary": data}), 200)
    response.headers["X-Cache"] = "HIT" if cache_hit else "MISS"
    return response


@leaves_bp.post("")
@role_required("Employee")
def create():
    """Create a new leave request for the currently authenticated employee."""
    payload = request.get_json(silent=True)
    leave = create_leave(g.current_user, payload)
    return jsonify(
        {
            "message": "Leave request submitted successfully.",
            "leave": leave,
        }
    ), 201


@leaves_bp.get("/<int:leave_id>")
@auth_required
def get_one(leave_id: int):
    """Retrieve a single leave request after enforcing Admin or Owner permission."""
    leave = get_leave(g.current_user, leave_id)
    return jsonify({"leave": leave}), 200


@leaves_bp.put("/<int:leave_id>")
@leaves_bp.patch("/<int:leave_id>")
@role_required("Employee")
def update(leave_id: int):
    """Update permitted fields on a Pending leave request owned by the caller."""
    payload = request.get_json(silent=True)
    partial = request.method == "PATCH"
    leave = update_leave(g.current_user, leave_id, payload, partial=partial)
    return jsonify(
        {
            "message": "Leave request updated successfully.",
            "leave": leave,
        }
    ), 200


@leaves_bp.delete("/<int:leave_id>")
@role_required("Employee")
def remove(leave_id: int):
    """Cancel/delete a Pending leave request owned by the caller."""
    deleted_id = delete_leave(g.current_user, leave_id)
    return jsonify(
        {
            "message": "Leave request cancelled successfully.",
            "id": deleted_id,
        }
    ), 200


@leaves_bp.patch("/<int:leave_id>/decision")
@role_required("Admin")
def decide(leave_id: int):
    """Approve or reject a Pending leave request with optional admin comment."""
    payload = request.get_json(silent=True)
    leave = decide_leave(g.current_user, leave_id, payload)
    return jsonify(
        {
            "message": f"Leave request {leave['status'].lower()} successfully.",
            "leave": leave,
        }
    ), 200
