"""Server-side input normalization and validation helpers."""

from datetime import date

from .exceptions import ForbiddenError, ValidationError

ALLOWED_LEAVE_TYPES = ("Annual", "Sick", "Casual", "Unpaid", "Emergency")
ALLOWED_STATUSES = ("Pending", "Approved", "Rejected")
DECISION_STATUSES = ("Approved", "Rejected")

_LEAVE_TYPE_MAP = {item.lower(): item for item in ALLOWED_LEAVE_TYPES}
_STATUS_MAP = {item.lower(): item for item in ALLOWED_STATUSES}


def parse_iso_date(value: object, field_name: str) -> date:
    """Parse an ISO-8601 date string (YYYY-MM-DD) or raise ValidationError."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"'{field_name}' is required in YYYY-MM-DD format.")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValidationError(
            f"'{field_name}' must be a valid date in YYYY-MM-DD format."
        ) from exc


def normalize_leave_type(value: object) -> str:
    """Validate and normalize leave_type against the allowed set."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("'leave_type' is required.")
    normalized = _LEAVE_TYPE_MAP.get(value.strip().lower())
    if not normalized:
        allowed = ", ".join(ALLOWED_LEAVE_TYPES)
        raise ValidationError(f"'leave_type' must be one of: {allowed}.")
    return normalized


def normalize_status(value: object, allowed: tuple[str, ...] = ALLOWED_STATUSES) -> str:
    """Validate and normalize status against an allowed tuple."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("'status' is required.")
    normalized = _STATUS_MAP.get(value.strip().lower())
    if not normalized or normalized not in allowed:
        raise ValidationError(f"'status' must be one of: {', '.join(allowed)}.")
    return normalized


def validate_reason(value: object) -> str:
    """Validate and normalize the leave request reason."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("'reason' is required.")
    cleaned = value.strip()
    if len(cleaned) < 3:
        raise ValidationError("'reason' must be at least 3 characters long.")
    if len(cleaned) > 1000:
        raise ValidationError("'reason' must not exceed 1000 characters.")
    return cleaned


def validate_leave_payload(
    data: dict | None,
    *,
    partial: bool = False,
    existing_start: date | None = None,
    existing_end: date | None = None,
) -> dict:
    """Validate employee leave creation or update payloads."""
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object.")

    # Employees must never be allowed to set or alter status or admin_comment
    for protected_field in ("status", "admin_comment", "employee_id"):
        if protected_field in data:
            raise ForbiddenError(
                f"Employees cannot set or modify '{protected_field}'."
            )

    cleaned: dict = {}

    if not partial or "leave_type" in data:
        cleaned["leave_type"] = normalize_leave_type(data.get("leave_type"))

    if not partial or "start_date" in data:
        cleaned["start_date"] = parse_iso_date(data.get("start_date"), "start_date")

    if not partial or "end_date" in data:
        cleaned["end_date"] = parse_iso_date(data.get("end_date"), "end_date")

    if not partial or "reason" in data:
        cleaned["reason"] = validate_reason(data.get("reason"))

    if partial and not cleaned:
        raise ValidationError(
            "Provide at least one editable field: leave_type, start_date, end_date, or reason."
        )

    effective_start = cleaned.get("start_date", existing_start)
    effective_end = cleaned.get("end_date", existing_end)
    if effective_start is not None and effective_end is not None:
        if effective_end < effective_start:
            raise ValidationError("'end_date' must not precede 'start_date'.")

    return cleaned


def validate_decision_payload(data: dict | None) -> dict:
    """Validate administrator approval/rejection payload."""
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object.")

    status = normalize_status(data.get("status"), allowed=DECISION_STATUSES)
    raw_comment = data.get("admin_comment")
    admin_comment = None
    if raw_comment is not None:
        if not isinstance(raw_comment, str):
            raise ValidationError("'admin_comment' must be a string.")
        stripped = raw_comment.strip()
        if len(stripped) > 1000:
            raise ValidationError("'admin_comment' must not exceed 1000 characters.")
        admin_comment = stripped or None

    return {"status": status, "admin_comment": admin_comment}
