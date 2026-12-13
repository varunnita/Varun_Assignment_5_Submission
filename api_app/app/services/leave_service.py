"""Leave request business logic, RBAC enforcement, and scoped caching."""

import logging
from sqlalchemy import func

from ..extensions import cache, db
from ..models import Employee, LeaveRequest
from ..utils.exceptions import ForbiddenError, NotFoundError, ValidationError
from ..utils.validators import (
    normalize_status,
    parse_iso_date,
    validate_decision_payload,
    validate_leave_payload,
)

logger = logging.getLogger("api_app")


def _registry_key(scope: str) -> str:
    return f"cache_registry:{scope}"


def _cache_set_scoped(scope: str, key: str, value: object) -> None:
    """Store a value in Flask-Caching and register its key under a scope."""
    cache.set(key, value)
    reg_key = _registry_key(scope)
    keys = cache.get(reg_key) or set()
    if not isinstance(keys, set):
        keys = set(keys)
    keys.add(key)
    # Keep registry at least as long as cached items
    cache.set(reg_key, keys, timeout=3600)


def invalidate_leave_caches(employee_id: int) -> None:
    """Invalidate cached leave lists and summaries for an employee and admin."""
    scopes = ("admin", f"emp:{employee_id}")
    cleared_count = 0
    for scope in scopes:
        reg_key = _registry_key(scope)
        keys = cache.get(reg_key) or set()
        for key in keys:
            cache.delete(key)
            cleared_count += 1
        cache.delete(reg_key)

    logger.info(
        "Cache invalidated: employee_id=%s cleared_keys=%s",
        employee_id,
        cleared_count,
    )


def _build_list_cache_key(current_user: Employee, filters: dict) -> tuple[str, str]:
    """Build a role-isolated cache scope and deterministic key for leave list queries."""
    status_f = filters.get("status") or "all"
    emp_f = filters.get("employee_id") or "all"
    start_f = filters.get("start_date") or "none"
    end_f = filters.get("end_date") or "none"

    if current_user.role == "Admin":
        scope = "admin"
        key = f"leaves:admin:{status_f}:{emp_f}:{start_f}:{end_f}"
    else:
        scope = f"emp:{current_user.id}"
        key = f"leaves:emp:{current_user.id}:{status_f}:{start_f}:{end_f}"
    return scope, key


def _parse_list_filters(raw_filters: dict) -> dict:
    """Validate and normalize optional query string filters."""
    cleaned: dict = {}

    status_val = raw_filters.get("status", "").strip()
    if status_val:
        cleaned["status"] = normalize_status(status_val)

    emp_val = raw_filters.get("employee_id", "").strip()
    if emp_val:
        try:
            emp_id = int(emp_val)
            if emp_id <= 0:
                raise ValueError
            cleaned["employee_id"] = emp_id
        except ValueError as exc:
            raise ValidationError("'employee_id' filter must be a positive integer.") from exc

    start_val = raw_filters.get("start_date", "").strip()
    if start_val:
        cleaned["start_date"] = parse_iso_date(start_val, "start_date")

    end_val = raw_filters.get("end_date", "").strip()
    if end_val:
        cleaned["end_date"] = parse_iso_date(end_val, "end_date")

    if (
        "start_date" in cleaned
        and "end_date" in cleaned
        and cleaned["end_date"] < cleaned["start_date"]
    ):
        raise ValidationError("'end_date' filter must not precede 'start_date' filter.")

    return cleaned


def list_leaves(current_user: Employee, raw_filters: dict) -> tuple[list[dict], bool]:
    """List leave requests scoped by role, using role-isolated caching."""
    filters = _parse_list_filters(raw_filters)
    scope, cache_key = _build_list_cache_key(current_user, filters)

    cached = cache.get(cache_key)
    if cached is not None:
        logger.info("Cache HIT: key=%s actor_id=%s", cache_key, current_user.id)
        return cached, True

    logger.info("Cache MISS: key=%s actor_id=%s", cache_key, current_user.id)
    query = LeaveRequest.query

    if current_user.role != "Admin":
        query = query.filter(LeaveRequest.employee_id == current_user.id)
    elif "employee_id" in filters:
        query = query.filter(LeaveRequest.employee_id == filters["employee_id"])

    if "status" in filters:
        query = query.filter(LeaveRequest.status == filters["status"])
    if "start_date" in filters:
        query = query.filter(LeaveRequest.start_date >= filters["start_date"])
    if "end_date" in filters:
        query = query.filter(LeaveRequest.end_date <= filters["end_date"])

    records = query.order_by(LeaveRequest.created_at.desc(), LeaveRequest.id.desc()).all()
    result = [record.to_dict(include_employee=True) for record in records]

    _cache_set_scoped(scope, cache_key, result)
    return result, False


def get_leave_summary(current_user: Employee) -> tuple[dict, bool]:
    """Return aggregated counts (total, pending, approved, rejected) with caching."""
    if current_user.role == "Admin":
        scope = "admin"
        cache_key = "summary:admin"
    else:
        scope = f"emp:{current_user.id}"
        cache_key = f"summary:emp:{current_user.id}"

    cached = cache.get(cache_key)
    if cached is not None:
        logger.info("Cache HIT: key=%s actor_id=%s", cache_key, current_user.id)
        return cached, True

    logger.info("Cache MISS: key=%s actor_id=%s", cache_key, current_user.id)
    query = db.session.query(LeaveRequest.status, func.count(LeaveRequest.id))
    if current_user.role != "Admin":
        query = query.filter(LeaveRequest.employee_id == current_user.id)

    rows = query.group_by(LeaveRequest.status).all()
    counts = {"Pending": 0, "Approved": 0, "Rejected": 0}
    for status_name, count_val in rows:
        if status_name in counts:
            counts[status_name] = int(count_val)

    summary = {
        "total": sum(counts.values()),
        "pending": counts["Pending"],
        "approved": counts["Approved"],
        "rejected": counts["Rejected"],
    }
    _cache_set_scoped(scope, cache_key, summary)
    return summary, False


def create_leave(current_user: Employee, data: dict | None) -> dict:
    """Create a new Pending leave request for the current employee."""
    if current_user.role != "Employee":
        logger.warning(
            "Authorization denied on create_leave: actor_id=%s role=%s",
            current_user.id,
            current_user.role,
        )
        raise ForbiddenError("Only employees can submit leave requests.")

    cleaned = validate_leave_payload(data, partial=False)
    leave = LeaveRequest(
        employee_id=current_user.id,
        leave_type=cleaned["leave_type"],
        start_date=cleaned["start_date"],
        end_date=cleaned["end_date"],
        reason=cleaned["reason"],
        status="Pending",
        admin_comment=None,
    )
    db.session.add(leave)
    db.session.commit()

    invalidate_leave_caches(current_user.id)
    logger.info(
        "Leave request created: request_id=%s actor_id=%s leave_type=%s",
        leave.id,
        current_user.id,
        leave.leave_type,
    )
    return leave.to_dict(include_employee=True)


def _get_leave_or_404(leave_id: int) -> LeaveRequest:
    leave = db.session.get(LeaveRequest, leave_id)
    if leave is None:
        raise NotFoundError("Leave request not found.")
    return leave


def get_leave(current_user: Employee, leave_id: int) -> dict:
    """Retrieve a single leave request after enforcing Admin or Owner access."""
    leave = _get_leave_or_404(leave_id)
    if current_user.role != "Admin" and leave.employee_id != current_user.id:
        logger.warning(
            "Authorization denied (ownership violation) on get_leave: actor_id=%s request_id=%s owner_id=%s",
            current_user.id,
            leave.id,
            leave.employee_id,
        )
        raise ForbiddenError("You do not have permission to view this leave request.")
    return leave.to_dict(include_employee=True)


def update_leave(
    current_user: Employee,
    leave_id: int,
    data: dict | None,
    *,
    partial: bool = False,
) -> dict:
    """Update permitted fields on a Pending leave request owned by current_user."""
    leave = _get_leave_or_404(leave_id)
    if leave.employee_id != current_user.id:
        logger.warning(
            "Authorization denied (ownership violation) on update_leave: actor_id=%s request_id=%s owner_id=%s",
            current_user.id,
            leave.id,
            leave.employee_id,
        )
        raise ForbiddenError("You can only edit your own leave requests.")

    if leave.status != "Pending":
        raise ValidationError("Only Pending leave requests can be edited.")

    cleaned = validate_leave_payload(
        data,
        partial=partial,
        existing_start=leave.start_date,
        existing_end=leave.end_date,
    )
    for field, value in cleaned.items():
        setattr(leave, field, value)

    db.session.commit()
    invalidate_leave_caches(current_user.id)

    logger.info(
        "Leave request updated: request_id=%s actor_id=%s",
        leave.id,
        current_user.id,
    )
    return leave.to_dict(include_employee=True)


def delete_leave(current_user: Employee, leave_id: int) -> int:
    """Cancel/delete a Pending leave request owned by current_user."""
    leave = _get_leave_or_404(leave_id)
    if leave.employee_id != current_user.id:
        logger.warning(
            "Authorization denied (ownership violation) on delete_leave: actor_id=%s request_id=%s owner_id=%s",
            current_user.id,
            leave.id,
            leave.employee_id,
        )
        raise ForbiddenError("You can only cancel your own leave requests.")

    if leave.status != "Pending":
        raise ValidationError("Only Pending leave requests can be cancelled.")

    deleted_id = leave.id
    owner_id = leave.employee_id
    db.session.delete(leave)
    db.session.commit()
    invalidate_leave_caches(owner_id)

    logger.info(
        "Leave request cancelled: request_id=%s actor_id=%s",
        deleted_id,
        current_user.id,
    )
    return deleted_id


def decide_leave(current_user: Employee, leave_id: int, data: dict | None) -> dict:
    """Approve or reject a Pending leave request (Admin only)."""
    if current_user.role != "Admin":
        logger.warning(
            "Authorization denied on decide_leave: actor_id=%s role=%s request_id=%s",
            current_user.id,
            current_user.role,
            leave_id,
        )
        raise ForbiddenError("Only administrators can approve or reject requests.")

    leave = _get_leave_or_404(leave_id)
    if leave.status != "Pending":
        raise ValidationError(
            f"Cannot change decision: request is already {leave.status}."
        )

    cleaned = validate_decision_payload(data)
    leave.status = cleaned["status"]
    leave.admin_comment = cleaned["admin_comment"]
    db.session.commit()

    invalidate_leave_caches(leave.employee_id)
    logger.info(
        "Leave request decided: request_id=%s actor_id=%s new_status=%s",
        leave.id,
        current_user.id,
        leave.status,
    )
    return leave.to_dict(include_employee=True)


def list_employees() -> list[dict]:
    """Return all employees ordered by name (Admin filter helper)."""
    employees = Employee.query.order_by(Employee.full_name.asc()).all()
    return [emp.to_dict() for emp in employees]
