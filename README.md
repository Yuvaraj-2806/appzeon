# Appzeon

Appzeon is a project and team management platform for Admins, Project Managers, and Developers. Admins manage users and projects, Project Managers organize teams and assign tasks, and Developers track assigned work, comment, and submit tasks for review.

## Tech Stack

- **Frontend:** Next.js 14 (App Router), React 18, JavaScript, Tailwind CSS, Recharts, React Hook Form, Zod, Axios
- **Backend:** Python 3.10+, FastAPI, Pydantic v2, Motor (async MongoDB driver), PyMongo, PyJWT, bcrypt
- **Database:** MongoDB (collections, indexes, `$jsonSchema` validators, and `$facet` aggregation pipelines)
- **Testing:** pytest, pytest-asyncio, pytest-cov, httpx

## Prerequisites

- Python 3.10 or higher
- Node.js 18 or higher (tested with Node 22) and npm
- MongoDB running locally (default `mongodb://localhost:27017`) or accessible via connection URI
- On Windows, run `./start.sh` and `./stop.sh` using Git Bash or WSL

## Setup

1. Clone the repository and move into the project folder:

```bash
git clone https://github.com/Yuvaraj-2806/appzeon.git
cd appzeon
```

2. Create the backend and frontend environment files from the examples:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

3. Generate a JWT secret and set it as `JWT_SECRET_KEY` in `backend/.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

4. Update `MONGODB_URI`, `DEFAULT_ADMIN_PASSWORD`, `DEFAULT_PM_PASSWORD`, and `DEFAULT_DEV_PASSWORD` in `backend/.env` if needed.

### Environment Variables

| File | Variable | Purpose |
| --- | --- | --- |
| `backend/.env` | `APP_NAME` | API title shown in OpenAPI docs |
| `backend/.env` | `APP_ENV` | Environment label (`development`, `production`) |
| `backend/.env` | `DEBUG` | Enable debug mode (`true` or `false`) |
| `backend/.env` | `MONGODB_URI` | MongoDB connection string |
| `backend/.env` | `MONGODB_DB_NAME` | Target MongoDB database name |
| `backend/.env` | `JWT_SECRET_KEY` | Signing key for JWT access tokens |
| `backend/.env` | `JWT_ALGORITHM` | JWT algorithm (`HS256`) |
| `backend/.env` | `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime in minutes (5 to 1440) |
| `backend/.env` | `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `backend/.env` | `DEFAULT_ADMIN_NAME` | Display name for the seeded Admin |
| `backend/.env` | `DEFAULT_ADMIN_EMAIL` | Login email for the seeded Admin |
| `backend/.env` | `DEFAULT_ADMIN_PASSWORD` | Password for the seeded Admin |
| `backend/.env` | `DEFAULT_PM_NAME` | Display name for the seeded Project Manager |
| `backend/.env` | `DEFAULT_PM_EMAIL` | Login email for the seeded Project Manager |
| `backend/.env` | `DEFAULT_PM_PASSWORD` | Password for seeded Project Managers |
| `backend/.env` | `DEFAULT_DEV_NAME` | Display name for the seeded Developer |
| `backend/.env` | `DEFAULT_DEV_EMAIL` | Login email for the seeded Developer |
| `backend/.env` | `DEFAULT_DEV_PASSWORD` | Password for seeded Developers |
| `frontend/.env.local` | `NEXT_PUBLIC_API_URL` | Base URL of the FastAPI backend |

## Running and Stopping

Start both the FastAPI backend (port `8000`) and the Next.js production server (port `3000`) with one command:

```bash
./start.sh
```

On the first run, `start.sh` creates `backend/.venv`, installs `backend/requirements.txt`, installs `frontend/node_modules` with `npm ci`, checks that MongoDB responds, runs `seed.py`, builds the Next.js frontend, starts both services detached in the background, and waits for health checks to pass. The script exits after printing the URLs while both services keep running until you stop them.

- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
- **PID files:** `.pids/backend.pid`, `.pids/frontend.pid`
- **Logs:** `logs/backend.log`, `logs/frontend.log`

Stop both services and clean up PID files:

```bash
./stop.sh
```

## Demo Logins

These accounts are created by `backend/seed.py` using the defaults in `backend/.env`:

| Role | Name | Email | Password |
| --- | --- | --- | --- |
| Admin | Admin | `admin@appzeon.com` | `Admin@12345` |
| Project Manager | Project Manager | `pm@appzeon.com` | `Manager@12345` |
| Developer | Developer | `dev@appzeon.com` | `Developer@12345` |

## Role Permission Matrix

| Area | Admin | Project Manager | Developer |
| --- | --- | --- | --- |
| Users (`GET/POST/PUT/DELETE /users`) | Full access (cannot delete/deactivate self) | `403` (`GET /users/developers` allowed) | `403` |
| Projects (`POST/DELETE /projects`) | Create and delete any project | `403` | `403` |
| Projects (`GET /projects`) | View all projects | View managed projects only | View projects where member |
| Projects (`PUT /projects/{id}`) | Edit any field including manager | Edit own projects and developer list only | `403` |
| Tasks (`POST/PUT/DELETE /tasks`) | Full access on all tasks | Manage tasks in own projects only | `403` |
| Tasks (`GET /tasks`) | View all tasks | View tasks in managed projects | View assigned tasks only |
| Task status (`PATCH /tasks/{id}/status`) | Set any status | Set any status on own projects | Move own task to `In Progress` or `In Review` only |
| Comments (`/tasks/{id}/comments`) | Read and post on all tasks; delete any | Read and post on own projects; delete own | Read and post on assigned tasks; delete own |
| Activity (`/tasks/{id}/activity`, `/activity`) | View task activity and global `/activity` | View task activity in own projects | View activity on assigned tasks |
| Dashboards (`/dashboard/*`) | `/dashboard/admin` | `/dashboard/manager` | `/dashboard/developer` |

## Database Design

The application uses five MongoDB collections defined in `backend/app/models/` and initialized with strict `$jsonSchema` validation rules in `backend/app/core/database.py`:

- `users`: `_id`, `name`, `email`, `password_hash`, `role`, `is_active`, `created_at`, `updated_at`
- `projects`: `_id`, `name`, `description`, `status`, `start_date`, `end_date`, `manager_id`, `member_ids`, `created_by`, `created_at`, `updated_at`
- `tasks`: `_id`, `title`, `description`, `project_id`, `assigned_to`, `created_by`, `priority`, `status`, `start_date`, `due_date`, `created_at`, `updated_at`
- `comments`: `_id`, `task_id`, `project_id`, `author_id`, `content`, `created_at`, `updated_at`
- `activity_logs`: `_id`, `entity_type`, `entity_id`, `project_id`, `task_id`, `actor_id`, `action`, `old_value`, `new_value`, `details`, `created_at`

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : "manages (manager_id)"
    USERS }o--o{ PROJECTS : "member_ids"
    USERS ||--o{ TASKS : "assigned_to / created_by"
    PROJECTS ||--o{ TASKS : "project_id"
    TASKS ||--o{ COMMENTS : "task_id"
    USERS ||--o{ COMMENTS : "author_id"
    PROJECTS ||--o{ ACTIVITY_LOGS : "project_id"
    TASKS ||--o{ ACTIVITY_LOGS : "task_id"
    USERS ||--o{ ACTIVITY_LOGS : "actor_id"
```

## Indexing Decisions and Aggregations

All indexes are created at startup in `backend/app/core/database.py`:

- `users`:
  - `idx_users_email_unique` (`email` unique): enforces unique accounts and speeds up login lookups.
  - `idx_users_role` (`role`): filters users by role (`GET /users`, `GET /users/developers`).
  - `idx_users_is_active` (`is_active`): filters active accounts in user management and dropdowns.
- `projects`:
  - `idx_projects_manager_id` (`manager_id`): scopes `GET /projects` and `/dashboard/manager` to the Project Manager.
  - `idx_projects_member_ids` (`member_ids` multikey): scopes `GET /projects` and `/dashboard/developer` to projects a developer belongs to.
  - `idx_projects_status` (`status`): supports status filtering on the project list.
  - `idx_projects_dates` (`start_date`, `end_date`): supports date range filtering and timeline sorting.
  - `idx_projects_name` (`name`): supports project name search and sorting.
- `tasks`:
  - `idx_tasks_project_id` (`project_id`): speeds up project-scoped task queries and cascade deletes.
  - `idx_tasks_assigned_to` (`assigned_to`): scopes developer task lists and personal dashboards.
  - `idx_tasks_status` (`status`): supports status filtering.
  - `idx_tasks_priority` (`priority`): supports priority filtering.
  - `idx_tasks_due_date` (`due_date`): supports due-date sorting, overdue filtering, and upcoming deadlines.
  - `idx_tasks_assigned_status` (`assigned_to`, `status`): optimizes developer open-task and status counts.
  - `idx_tasks_project_status` (`project_id`, `status`): optimizes project-level status breakdowns.
- `comments`:
  - `idx_comments_task_created` (`task_id`, `created_at` asc): loads paginated task comments oldest-first without an in-memory sort.
  - `idx_comments_author_id` (`author_id`): supports author lookups.
- `activity_logs`:
  - `idx_activity_task_created` (`task_id`, `created_at` desc): loads task history newest-first.
  - `idx_activity_project_created` (`project_id`, `created_at` desc): filters overall activity by project newest-first.
  - `idx_activity_created_at` (`created_at` desc): sorts global `/activity` newest-first when no `project_id` filter is given.
  - `idx_activity_actor_id` (`actor_id`): supports actor lookups.

Each dashboard endpoint uses a single MongoDB `$facet` aggregation pipeline (`$match`, `$group`, `$lookup`) so status counts, priority counts, overdue totals, per-developer workload, per-project counts, and upcoming deadlines are computed in the database instead of loading full task lists into Python.

## API Overview

- `/health`: service and MongoDB ping status.
- `/auth`: registration (locked to `developer`), login, `/auth/me` read and name update, password change.
- `/users`: Admin user CRUD, role/active updates, and `/users/developers` dropdown list for Admin and PM.
- `/projects`: role-scoped project CRUD, member management, search, filters, and cascade task deletion.
- `/tasks`: role-scoped task CRUD, workflow status transitions (`PATCH /tasks/{id}/status`), search, filters, and `overdue` flag.
- `/tasks/{task_id}/comments`: task comments with author metadata and author/Admin deletion.
- `/tasks/{task_id}/activity` and `/activity`: automatic audit history for project and task events.
- `/dashboard/admin`, `/dashboard/manager`, `/dashboard/developer`: role-scoped dashboard metrics.

See http://localhost:8000/docs for request schemas, response models, and bearer token testing.

## Security Notes

- Passwords are hashed with `bcrypt` and never returned in API responses.
- JWT access tokens expire according to `ACCESS_TOKEN_EXPIRE_MINUTES` and are verified on every protected request alongside an active-user check (`is_active`).
- Role checks (`require_roles`) and object-level ownership checks run in backend dependencies and services; unauthorized resource IDs return `404` and forbidden actions return `403`.
- CORS origins and secrets are read from `.env` files only.

## Running Tests

`backend/requirements.txt` includes both runtime and test dependencies (`pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`). The test suite contains 55 tests across 8 test files (`backend/tests/`), runs against an isolated `appzeon_test` database, and drops it after each test.

```bash
cd backend
./.venv/Scripts/python.exe -m pytest -v --cov=app --cov-report=term-missing
```

On Linux or macOS, replace `./.venv/Scripts/python.exe` with `./.venv/bin/python`. Saved test output and details are in `docs/test-results.txt` and `docs/testing.md`.

## Screenshots

The screenshot checklist is in `docs/screenshots/README.md`. Captured screenshots will be placed in `docs/screenshots/`:

- `docs/screenshots/01-login.png` (pending capture)
- `docs/screenshots/02-register.png` (pending capture)
- `docs/screenshots/03-admin-dashboard.png` (pending capture)
- `docs/screenshots/04-user-management.png` (pending capture)
- `docs/screenshots/05-projects-list.png` (pending capture)
- `docs/screenshots/06-project-details.png` (pending capture)
- `docs/screenshots/07-tasks-list.png` (pending capture)
- `docs/screenshots/08-task-details.png` (pending capture)
- `docs/screenshots/09-manager-dashboard.png` (pending capture)
- `docs/screenshots/10-developer-dashboard.png` (pending capture)
- `docs/screenshots/11-profile.png` (pending capture)
- `docs/screenshots/12-mobile-view.png` (pending capture)

## Troubleshooting

- **MongoDB is not reachable:** Confirm the MongoDB service is running on port `27017` and `MONGODB_URI` in `backend/.env` matches.
- **Port 8000 or 3000 already in use:** Run `./stop.sh` first, or stop the process using that port before running `./start.sh`.
- **Missing `.env` error:** Copy `backend/.env.example` to `backend/.env` and `frontend/.env.example` to `frontend/.env.local`, and update `JWT_SECRET_KEY`.
- **Windows line ending errors in `start.sh` / `stop.sh`:** Ensure `.gitattributes` keeps `*.sh` as LF (`git checkout -- start.sh stop.sh` or `sed -i 's/\r$//' start.sh stop.sh`).
