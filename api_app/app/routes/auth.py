"""Authentication endpoints: login and current-user profile."""

from flask import Blueprint, g, jsonify, request

from ..services.auth_service import authenticate_employee
from ..utils.decorators import auth_required

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/login")
def login():
    """Validate credentials and issue a JWT access token."""
    payload = request.get_json(silent=True)
    access_token, user = authenticate_employee(payload)
    return jsonify(
        {
            "access_token": access_token,
            "token_type": "Bearer",
            "user": user,
        }
    ), 200


@auth_bp.get("/me")
@auth_required
def me():
    """Return the currently authenticated user's non-sensitive profile."""
    return jsonify({"user": g.current_user.to_dict()}), 200
