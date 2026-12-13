"""Authentication and role-based access control decorators."""

import logging
from functools import wraps
from flask import g
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from ..extensions import db
from ..models import Employee
from .exceptions import AuthenticationError, ForbiddenError

logger = logging.getLogger("api_app")


def auth_required(fn):
    """Require a valid JWT and load the active Employee record into flask.g."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        identity = get_jwt_identity()
        try:
            user_id = int(identity)
        except (TypeError, ValueError) as exc:
            raise AuthenticationError("Invalid authentication token.") from exc

        user = db.session.get(Employee, user_id)
        if user is None or not user.is_active:
            logger.warning(
                "Authentication rejected for missing or inactive user_id=%s",
                user_id,
            )
            raise AuthenticationError("Authentication required.")

        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def role_required(*allowed_roles: str):
    """Require that the authenticated user has one of the allowed roles."""

    def decorator(fn):
        @wraps(fn)
        @auth_required
        def wrapper(*args, **kwargs):
            user = g.current_user
            if user.role not in allowed_roles:
                logger.warning(
                    "Authorization denied: actor_id=%s role=%s required_roles=%s",
                    user.id,
                    user.role,
                    ",".join(allowed_roles),
                )
                raise ForbiddenError(
                    "You do not have permission to perform this action."
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator
