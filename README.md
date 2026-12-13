# Employee Leave Management System (Flask Full-Stack Application)

A secure, modular, two-tier **Employee Leave Management System** built with **Python**, **Flask**, **SQLAlchemy**, **Flask-JWT-Extended**, **Flask-Caching**, **Flask-WTF (CSRF)**, **Bootstrap 5**, and **jQuery AJAX**.

The project strictly separates the **REST API backend (`api_app`)** from the **Client web application (`client_app`)**. Browser JavaScript communicates exclusively with the Client Flask application via jQuery AJAX; the Client Flask application stores the JWT access token server-side inside Flask's `HttpOnly` session and attaches it to server-to-server REST API requests, keeping credentials and tokens completely out of browser JavaScript and `localStorage`.

---

## Table of Contents

1. [System Architecture](#1-system-architecture)
2. [Project Structure](#2-project-structure)
3. [Database Design](#3-database-design)
4. [Prerequisites & Installation](#4-prerequisites--installation)
5. [Environment Variables](#5-environment-variables)
6. [Database Setup & Admin Account Creation](#6-database-setup--admin-account-creation)
7. [Running the Applications](#7-running-the-applications)
8. [REST API Reference](#8-rest-api-reference)
9. [Caching Strategy & Verification](#9-caching-strategy--verification)
10. [Logging & Log Rotation](#10-logging--log-rotation)
11. [Security Controls](#11-security-controls)
12. [Automated Testing (Pytest)](#12-automated-testing-pytest)
13. [Evaluation Demonstration Checklist](#13-evaluation-demonstration-checklist)

---

## 1. System Architecture

```text
Browser (Bootstrap 5 + jQuery AJAX + CSRF Meta Token)
   │
   ▼  jQuery AJAX (JSON + X-CSRFToken, no JWT in JS/localStorage)
Flask Client Application (client_app — Port 5000)
   │  • Renders Jinja UI (/login, /dashboard, /admin)
   │  • Manages server-side Flask session (HttpOnly, SameSite=Lax)
   │  • Proxies /api/client/* requests & attaches Bearer JWT server-side
   │
   ▼  HTTP + Authorization: Bearer <JWT>
Flask REST API Application (api_app — Port 5001)
   │  • JWT authentication & Role/Ownership enforcement (RBAC)
   │  • Input validation & business state-transition rules
   │  • Scoped response caching (Flask-Caching) & structured audit logging
   │
   ▼  SQLAlchemy ORM (Parameterized Queries)
Relational Database (SQLite for local dev; MySQL compatible)
```

---

## 2. Project Structure

```text
Assignment_5/
├── .gitignore
├── pytest.ini                         # Root pytest configuration (runs both test suites)
├── requirements.txt                   # Combined dependencies for root setup/testing
├── README.md
├── api_app/                           # Independent Flask REST API application
│   ├── .env.example
│   ├── requirements.txt
│   ├── run.py
│   ├── migrations/                    # Flask-Migrate / Alembic schema migrations
│   ├── app/
│   │   ├── __init__.py                # App factory, JWT/error handlers, CLI commands
│   │   ├── config.py                  # Development, Testing, Production configs
│   │   ├── extensions.py              # db, migrate, jwt, cache, cors, SQLite FK pragma
│   │   ├── logging_config.py          # RotatingFileHandler + StreamHandler
│   │   ├── models.py                  # Employee and LeaveRequest models
│   │   ├── seed.py                    # Idempotent DB seeding via env vars
│   │   ├── routes/
│   │   │   ├── auth.py                # POST /api/auth/login, GET /api/auth/me
│   │   │   ├── leaves.py              # Leave CRUD, summary, and /decision endpoints
│   │   │   └── employees.py           # GET /api/employees (Admin filter support)
│   │   ├── services/
│   │   │   ├── auth_service.py        # Password verification & JWT issuance
│   │   │   └── leave_service.py       # Business rules, RBAC, scoped cache & invalidation
│   │   └── utils/
│   │       ├── decorators.py          # @auth_required, @role_required
│   │       ├── exceptions.py          # HTTP-mapped domain exceptions
│   │       └── validators.py          # Server-side date, type, and payload validation
│   └── tests/
│       ├── conftest.py
│       ├── test_auth.py
│       ├── test_leaves_api.py
│       ├── test_permissions.py
│       ├── test_cache.py
│       └── test_logging.py
└── client_app/                        # Independent Flask Client application
    ├── .env.example
    ├── requirements.txt
    ├── run.py
    ├── app/
    │   ├── __init__.py                # App factory, CSRFProtect, error handlers
    │   ├── config.py                  # Session cookie security & API base URL config
    │   ├── logging_config.py          # RotatingFileHandler + StreamHandler
    │   ├── routes/
    │   │   ├── auth.py                # /, /login, /auth/login, /auth/logout, /logout
    │   │   ├── pages.py               # /dashboard (Employee), /admin (Admin)
    │   │   └── api_proxy.py           # /api/client/* AJAX endpoints
    │   ├── services/
    │   │   └── api_client.py          # Server-side HTTP client attaching session JWT
    │   ├── static/
    │   │   ├── css/style.css
    │   │   └── js/
    │   │       ├── app.js             # Global CSRF header injection & XSS-safe helpers
    │   │       ├── login.js           # AJAX login handler
    │   │       ├── employee.js        # Employee dashboard AJAX CRUD & summary
    │   │       └── admin.js           # Admin console AJAX filters, history & decisions
    │   └── templates/
    │       ├── base.html
    │       ├── login.html
    │       ├── employee_dashboard.html
    │       ├── admin_dashboard.html
    │       └── error.html
    └── tests/
        ├── conftest.py                # In-process integration bridge to real API app
        └── test_client_routes.py
```

---

## 3. Database Design

Exactly **two core business tables** are used with a **one-to-many** relationship configured bidirectionally in SQLAlchemy (`Employee.leave_requests` ↔ `LeaveRequest.employee`):

### `employees` (`Employee`)
| Column | Type | Constraints / Rules |
| --- | --- | --- |
| `id` | Integer | Primary Key |
| `full_name` | String(120) | `NOT NULL` |
| `email` | String(255) | `UNIQUE`, `NOT NULL`, Indexed |
| `password_hash` | String(255) | `NOT NULL` (hashed via Werkzeug `generate_password_hash`) |
| `role` | String(20) | `NOT NULL`, CheckConstraint: `'Admin'` or `'Employee'` |
| `is_active` | Boolean | `NOT NULL`, Default `True` |
| `created_at` | DateTime | `NOT NULL`, UTC timestamp |

### `leave_requests` (`LeaveRequest`)
| Column | Type | Constraints / Rules |
| --- | --- | --- |
| `id` | Integer | Primary Key |
| `employee_id` | Integer | Foreign Key -> `employees.id` (`ON DELETE CASCADE`), `NOT NULL`, Indexed |
| `leave_type` | String(50) | `NOT NULL` (`Annual`, `Sick`, `Casual`, `Unpaid`, `Emergency`) |
| `start_date` | Date | `NOT NULL` |
| `end_date` | Date | `NOT NULL`, CheckConstraint: `end_date >= start_date` |
| `reason` | Text | `NOT NULL` (3–1000 chars) |
| `status` | String(20) | `NOT NULL`, Default `'Pending'`, CheckConstraint: `'Pending'`, `'Approved'`, or `'Rejected'` |
| `admin_comment` | Text | `NULL` (optional, Admin-only via decision endpoint) |
| `created_at` | DateTime | `NOT NULL`, UTC timestamp |

SQLite foreign key enforcement (`PRAGMA foreign_keys=ON`) is automatically enabled on every SQLAlchemy connection.

---

## 4. Prerequisites & Installation

- **Python 3.10+** (tested on Python 3.14.7)
- `pip` or `uv`
- Git

### Setup Virtual Environment (From Project Root)

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

*(Alternatively, `api_app/requirements.txt` and `client_app/requirements.txt` can be installed into separate virtual environments if running the two apps completely independently.)*

---

## 5. Environment Variables

Copy each `.env.example` to `.env` (`.env` files are excluded from Git via `.gitignore`):

```powershell
Copy-Item api_app\.env.example api_app\.env
Copy-Item client_app\.env.example client_app\.env
```

### `api_app/.env`
| Variable | Purpose | Default / Example |
| --- | --- | --- |
| `FLASK_ENV` | Environment mode (`development`, `testing`, `production`) | `development` |
| `API_PORT` | Port for the REST API server | `5001` |
| `SECRET_KEY` | Flask app secret key (32+ chars in prod) | *(set locally)* |
| `JWT_SECRET_KEY` | HMAC signing key for JWTs (32+ chars) | *(set locally)* |
| `JWT_ACCESS_TOKEN_EXPIRES_SECONDS` | Token TTL in seconds | `3600` |
| `DATABASE_URL` | SQLAlchemy DB URI (SQLite or MySQL) | `sqlite:///leave_management.db` |
| `CACHE_TYPE` | Flask-Caching backend (`SimpleCache` or `RedisCache`) | `SimpleCache` |
| `CACHE_DEFAULT_TIMEOUT` | Cache TTL in seconds | `60` |
| `CORS_ORIGINS` | Allowed frontend origins | `http://127.0.0.1:5000,http://localhost:5000` |
| `SEED_ADMIN_NAME` / `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` | Initial Admin account used by `seed-db` | *(set locally)* |

### `client_app/.env`
| Variable | Purpose | Default / Example |
| --- | --- | --- |
| `FLASK_ENV` | Environment mode | `development` |
| `CLIENT_PORT` | Port for the Client Flask server | `5000` |
| `SECRET_KEY` | Flask session & CSRF signing key (32+ chars) | *(set locally)* |
| `API_BASE_URL` | Base URL of the running REST API | `http://127.0.0.1:5001` |
| `SESSION_COOKIE_SECURE` | Set `true` over HTTPS in production; `false` for HTTP local dev only | `false` |
| `SESSION_COOKIE_SAMESITE` | Cookie SameSite policy | `Lax` |

> **Transport Security Note:** Local evaluation runs over `http://127.0.0.1` with `SESSION_COOKIE_SECURE=false` for classroom/local testing only. Production deployments must run behind HTTPS with `SESSION_COOKIE_SECURE=true` and strong randomly generated secrets.

---

## 6. Database Setup & Admin Account Creation

No real credentials or pre-populated `.db` files are committed to Git. Initialize the schema using **Flask-Migrate** and seed an initial Admin account (and optional demo employees) from your `.env` configuration:

```powershell
cd api_app
# Apply database migrations to create the tables
flask --app run.py db upgrade

# Seed the Admin account (reads SEED_ADMIN_EMAIL & SEED_ADMIN_PASSWORD from api_app/.env)
flask --app run.py seed-db
cd ..
```

To change the seeded Admin password before seeding, edit `SEED_ADMIN_PASSWORD` (and optionally `SEED_EMPLOYEE_PASSWORD`) in `api_app/.env`. Never commit `.env` to Git.

---

## 7. Running the Applications

Open **two separate terminals** (with the virtual environment activated):

**Terminal 1 — Start the REST API (`http://127.0.0.1:5001`):**
```powershell
cd api_app
python run.py
```

**Terminal 2 — Start the Client Application (`http://127.0.0.1:5000`):**
```powershell
cd client_app
python run.py
```

Then open **`http://127.0.0.1:5000`** in your browser:
- Log in with your seeded **Employee** account (e.g., `alice@company.com`) to access `/dashboard`.
- Log in with your seeded **Admin** account (e.g., `admin@company.com`) to access `/admin`.

---

## 8. REST API Reference

All API endpoints accept and return JSON. Protected endpoints require `Authorization: Bearer <token>`.

| Method & Endpoint | Purpose | Access | Status Codes |
| --- | --- | --- | --- |
| `GET /api/health` | Service health check | Public | `200` |
| `POST /api/auth/login` | Validate credentials & issue JWT | Public | `200`, `400`, `401` |
| `GET /api/auth/me` | Return current authenticated user | Authenticated | `200`, `401` |
| `GET /api/leaves` | List leave requests (supports `status`, `employee_id`, `start_date`, `end_date`) | Admin (all) / Employee (own) | `200`, `400`, `401` |
| `GET /api/leaves/summary` | Leave counts (`total`, `pending`, `approved`, `rejected`) | Admin (org) / Employee (own) | `200`, `401` |
| `POST /api/leaves` | Submit a new `Pending` leave request | Employee | `201`, `400`, `401`, `403` |
| `GET /api/leaves/{id}` | Retrieve one leave request | Admin / Owner | `200`, `401`, `403`, `404` |
| `PUT` / `PATCH /api/leaves/{id}` | Edit a `Pending` leave request | Owner | `200`, `400`, `401`, `403`, `404` |
| `DELETE /api/leaves/{id}` | Cancel/delete a `Pending` leave request | Owner | `200`, `400`, `401`, `403`, `404` |
| `PATCH /api/leaves/{id}/decision` | Approve or reject a `Pending` request + optional `admin_comment` | Admin | `200`, `400`, `401`, `403`, `404` |
| `GET /api/employees` | List employees for Admin history filter | Admin | `200`, `401`, `403` |

### Client Application BFF / AJAX Proxy Routes (`client_app`)
Browser jQuery AJAX calls target `/auth/login`, `/auth/logout`, and `/api/client/*` (`GET/POST /api/client/leaves`, `GET /api/client/leaves/summary`, `GET/PUT/PATCH/DELETE /api/client/leaves/<id>`, `PATCH /api/client/leaves/<id>/decision`, `GET /api/client/employees`). Every mutating route requires a valid CSRF token (`X-CSRFToken`).

---

## 9. Caching Strategy & Verification

- **Implementation:** `Flask-Caching` (`SimpleCache` for local evaluation; configurable to `RedisCache` / `MemcachedCache` in production via `CACHE_TYPE`).
- **TTL:** Short `60`-second default TTL (`CACHE_DEFAULT_TIMEOUT=60`).
- **Role-Isolated Cache Keys:**
  - Admin reads use `leaves:admin:{status}:{employee_id}:{start_date}:{end_date}` and `summary:admin`.
  - Employee reads use `leaves:emp:{user_id}:{status}:{start_date}:{end_date}` and `summary:emp:{user_id}`.
  - One employee can never receive another employee's cached private data.
  - Authentication endpoints (`/api/auth/login`, `/api/auth/me`) are **never cached**.
- **Automatic Invalidation:** Every `create`, `update`, `delete`, or `decision` operation invalidates the affected employee's scoped keys and the admin's scoped keys via `invalidate_leave_caches(employee_id)`.
- **Observability:** Responses from cached endpoints include an `X-Cache: MISS` or `X-Cache: HIT` header (also displayed in the Admin Console badge and logged in `api_app/logs/api.log`).

Verified live cache flow:
1. First `GET /api/client/leaves` -> `X-Cache: MISS`
2. Immediate second `GET /api/client/leaves` -> `X-Cache: HIT`
3. After `POST /api/client/leaves` (or `PATCH .../decision`) -> `Cache invalidated`
4. Next `GET /api/client/leaves` -> `X-Cache: MISS` returning fresh data

---

## 10. Logging & Log Rotation

Both applications configure Python `logging` with:
- Console `StreamHandler`
- `RotatingFileHandler` (`api_app/logs/api.log` and `client_app/logs/client.log`, `1 MB` max size, `5` backup files)

**Logged events:**
- **Lifecycle (`INFO`):** Application startup, environment, cache backend, and password-masked DB URI.
- **Authentication (`INFO` / `WARNING`):** Login success, failed login attempts, logout, and expired/invalid JWT rejections.
- **Authorization (`WARNING`):** Denied admin actions by employees and cross-employee ownership violations (`actor_id`, `request_id`, `owner_id`).
- **Business Activity (`INFO`):** Leave created, updated, cancelled, approved, or rejected (`request_id`, `actor_id`).
- **Errors (`ERROR`):** Unhandled exceptions logged with full stack traces server-side while returning safe generic JSON messages to clients.

Passwords, password hashes, JWTs, session cookies, and `SECRET_KEY` values are **never logged**.

---

## 11. Security Controls

- **Password Hashing:** Passwords hashed with `werkzeug.security.generate_password_hash` and verified with `check_password_hash`.
- **Token Handling:** JWT stored exclusively in the Client Flask server-side session (`SESSION_COOKIE_HTTPONLY=True`, `SameSite=Lax`, `Secure=True` in production), never exposed to JS or URLs.
- **CSRF Protection:** `Flask-WTF` `CSRFProtect` validates `X-CSRFToken` on all mutating client routes (`POST`, `PUT`, `PATCH`, `DELETE`).
- **Server-Side RBAC & Ownership:** Every API route enforces role (`Admin` vs `Employee`), record ownership (`leave.employee_id == current_user.id`), and status rules (`Pending` only) regardless of UI state.
- **Mass-Assignment Prevention:** Employee create/update payloads explicitly reject `status`, `admin_comment`, or `employee_id` with `403 Forbidden`.
- **XSS & SQLi Prevention:** SQLAlchemy ORM parameterized queries prevent SQL injection; Jinja autoescaping and jQuery `.text()` DOM insertion prevent XSS.
- **Restricted CORS:** API CORS is restricted to configured frontend origins (`CORS_ORIGINS`), not `*`.

---

## 12. Automated Testing (Pytest)

Tests run against an **isolated in-memory SQLite database** (`TestingConfig`) and clean up between tests without requiring either development server to be running.

### Run All Tests (From Project Root)
```powershell
pytest -v
```

### Run Individual Suites
```powershell
pytest -v api_app/tests/test_auth.py
pytest -v api_app/tests/test_leaves_api.py
pytest -v api_app/tests/test_permissions.py
pytest -v api_app/tests/test_cache.py
pytest -v api_app/tests/test_logging.py
pytest -v client_app/tests/test_client_routes.py
```

### Test Coverage Summary (28 Passing Tests)
- **Authentication & Sessions (4 API + 4 Client tests):** Valid login, invalid password rejection, inactive account rejection, `/api/auth/me` protection, server-side token storage (omitted from JSON), logout session clearing, expired/tampered token handling.
- **API CRUD & Validation (7 tests):** Create + bidirectional ORM relationship verification, list scoping, missing fields, `end_date < start_date` rejection, invalid `leave_type`, update/cancel on `Pending`, blocking edits/cancels on decided requests.
- **Role-Based Security & Ownership (7 tests):** Employee cannot view/edit/delete another employee's request by ID, cannot call `/decision`, cannot inject `status`/`admin_comment` via crafted JSON; Admin views all, approves/rejects `Pending`, cannot override already decided requests, cannot submit employee requests.
- **Client Routes & CSRF (3 tests):** Unauthenticated redirects/denials, Employee blocked from `/admin` (`403`), mutating requests blocked without valid `X-CSRFToken` (`400`).
- **Caching & Logging (3 tests):** `X-Cache: MISS` -> `HIT` -> invalidation on create/decision -> `MISS`, per-employee cache key isolation, audit logs verified without secret leakage.

---

## 13. Evaluation Demonstration Checklist

1. Run `flask --app run.py db upgrade` and `flask --app run.py seed-db` in `api_app/` to create `employees` and `leave_requests`.
2. Start `api_app` (`5001`) and `client_app` (`5000`) in separate terminals.
3. Log in as Employee (`alice@company.com`), create a leave request via the modal, and observe the AJAX summary & table update without page reload.
4. Edit/cancel a `Pending` request, and verify via API/curl that accessing another employee's request ID returns `403 Forbidden`.
5. Log in as Admin (`admin@company.com`), filter by status or employee history, and approve/reject a `Pending` request with a comment.
6. Observe the `Cache: MISS` -> `Cache: HIT` -> mutation -> `Cache: MISS` transitions in DevTools / Admin badge and `api_app/logs/api.log`.
7. Click **Logout** and confirm `/dashboard` and `/admin` redirect back to `/login`.
8. Run `pytest -v` from the project root and verify all `28` tests pass.
