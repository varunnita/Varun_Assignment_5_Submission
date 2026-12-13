"""Administrator endpoint for listing employees to support filtering & history."""

from flask import Blueprint, jsonify

from ..services.leave_service import list_employees
from ..utils.decorators import role_required

employees_bp = Blueprint("employees", __name__, url_prefix="/api/employees")


@employees_bp.get("")
@role_required("Admin")
def get_employees():
    """Return non-sensitive employee profiles for Admin filtering."""
    return jsonify({"employees": list_employees()}), 200
