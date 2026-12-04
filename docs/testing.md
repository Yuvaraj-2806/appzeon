# Backend Testing

## Test Database
Tests use a separate MongoDB database named `appzeon_test` configured in `backend/tests/conftest.py`. Each test runs against a fresh `appzeon_test` database with collections, validators, and indexes initialized, and drops `appzeon_test` on teardown. The development database (`appzeon`) is never modified by tests.

## How to Run Tests
From `backend/` on Windows:

```bash
.\.venv\Scripts\python.exe -m pytest -v
```

With coverage summary:

```bash
.\.venv\Scripts\python.exe -m pytest -v --cov=app --cov-report=term-missing
```

On Linux or macOS, replace `.\.venv\Scripts\python.exe` with `./.venv/bin/python`. The suite includes 55 tests across 8 test files.

## What Is Covered
- **Authentication & JWT (`tests/test_auth.py`):** Public registration locked to `developer`, duplicate email `409`, login success/failure, wrong password, `/auth/me`, password change, missing/invalid/expired/tampered JWTs, invalid ObjectId in `sub`, and deactivated user rejection.
- **Role-Based Access Control & IDOR (`tests/test_rbac_and_idor.py`):** Parametrized `403` checks across all role-restricted endpoints for Admin, Project Manager, and Developer, plus cross-user IDOR isolation (`404`/`403`) across `GET`, `PUT`, `PATCH`, `DELETE`, comments, and activity history.
- **User Management (`tests/test_users.py`):** Admin CRUD, search/role/active filters, self-deactivation/self-deletion protection (`400`), and `/users/developers` dropdown endpoint.
- **Projects & Tasks (`tests/test_projects.py`, `tests/test_tasks.py`):** Project CRUD and cascade task deletion, date and enum validation, project member assignment rules, developer status workflow rules, overdue filtering, and pagination.
- **Comments, Activity Logs & Dashboards (`tests/test_comments_activity.py`, `tests/test_dashboard.py`):** Comment access rules and ordering, automatic activity logging with resolved actor/assignee names, and MongoDB `$facet` dashboard aggregations across Admin, Project Manager, and Developer roles including the zero-task case.
- **Validation & Security Hygiene (`tests/test_validation_and_security.py`):** Partial update date validation, field length bounds, invalid ObjectIds returning `400`, `page_size` max enforcement, absence of `password_hash` in all responses, and list search/filter/sort parameters.
