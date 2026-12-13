"""Database initialization and non-production seed utilities."""

import logging
import os
from datetime import date, timedelta

from .extensions import db
from .models import Employee, LeaveRequest

logger = logging.getLogger("api_app")


def seed_initial_data() -> dict:
    """Seed one Admin account and optional demo employees from environment variables."""
    admin_name = os.environ.get("SEED_ADMIN_NAME", "System Administrator")
    admin_email = os.environ.get("SEED_ADMIN_EMAIL", "admin@company.com").strip().lower()
    admin_password = os.environ.get("SEED_ADMIN_PASSWORD")

    if not admin_password:
        raise ValueError(
            "SEED_ADMIN_PASSWORD must be set in your environment or .env before seeding."
        )

    created = {"admin": False, "employees": 0, "leaves": 0}

    admin = Employee.query.filter_by(email=admin_email).first()
    if admin is None:
        admin = Employee(
            full_name=admin_name,
            email=admin_email,
            role="Admin",
            is_active=True,
        )
        admin.set_password(admin_password)
        db.session.add(admin)
        db.session.flush()
        created["admin"] = True
        logger.info("Seeded Admin account: email=%s", admin_email)

    if os.environ.get("SEED_DEMO_EMPLOYEES", "true").lower() == "true":
        demo_password = os.environ.get("SEED_EMPLOYEE_PASSWORD", "EmployeePass123!")
        demo_users = [
            ("Alice Johnson", "alice@company.com"),
            ("Bob Smith", "bob@company.com"),
        ]
        seeded_employees = []
        for full_name, email in demo_users:
            emp = Employee.query.filter_by(email=email).first()
            if emp is None:
                emp = Employee(
                    full_name=full_name,
                    email=email,
                    role="Employee",
                    is_active=True,
                )
                emp.set_password(demo_password)
                db.session.add(emp)
                db.session.flush()
                created["employees"] += 1
            seeded_employees.append(emp)

        if seeded_employees and LeaveRequest.query.count() == 0:
            today = date.today()
            samples = [
                LeaveRequest(
                    employee_id=seeded_employees[0].id,
                    leave_type="Annual",
                    start_date=today + timedelta(days=5),
                    end_date=today + timedelta(days=7),
                    reason="Family vacation out of town.",
                    status="Pending",
                ),
                LeaveRequest(
                    employee_id=seeded_employees[0].id,
                    leave_type="Sick",
                    start_date=today - timedelta(days=10),
                    end_date=today - timedelta(days=9),
                    reason="Seasonal flu recovery.",
                    status="Approved",
                    admin_comment="Approved. Wishing you a speedy recovery.",
                ),
                LeaveRequest(
                    employee_id=seeded_employees[1].id,
                    leave_type="Casual",
                    start_date=today + timedelta(days=12),
                    end_date=today + timedelta(days=12),
                    reason="Personal errand and bank appointment.",
                    status="Pending",
                ),
            ]
            db.session.add_all(samples)
            created["leaves"] = len(samples)

    db.session.commit()
    return created
