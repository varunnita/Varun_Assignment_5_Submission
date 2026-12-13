"""Authentication service handling credential verification and JWT issuance."""

import logging
from flask_jwt_extended import create_access_token

from ..models import Employee
from ..utils.exceptions import AuthenticationError, ValidationError

logger = logging.getLogger("api_app")


def authenticate_employee(data: dict | None) -> tuple[str, dict]:
    """Verify email/password credentials and issue a signed JWT access token."""
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object.")

    raw_email = data.get("email")
    raw_password = data.get("password")

    if not isinstance(raw_email, str) or not raw_email.strip():
        raise ValidationError("'email' is required.")
    if not isinstance(raw_password, str) or not raw_password:
        raise ValidationError("'password' is required.")

    email = raw_email.strip().lower()
    user = Employee.query.filter_by(email=email).first()

    if user is None or not user.check_password(raw_password):
        logger.warning(
            "Authentication failed: email=%s reason=invalid_credentials",
            email,
        )
        raise AuthenticationError("Invalid email or password.")

    if not user.is_active:
        logger.warning(
            "Authentication failed: user_id=%s email=%s reason=inactive_account",
            user.id,
            user.email,
        )
        raise AuthenticationError("Account is inactive. Contact an administrator.")

    access_token = create_access_token(
        identity=str(user.id),
        additional_claims={
            "role": user.role,
            "email": user.email,
            "full_name": user.full_name,
        },
    )

    logger.info(
        "Authentication succeeded: user_id=%s email=%s role=%s",
        user.id,
        user.email,
        user.role,
    )
    return access_token, user.to_dict()
