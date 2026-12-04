from datetime import timedelta

from httpx import AsyncClient
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models import UserRole
from app.utils.object_id import utc_now
from tests.conftest import seed_user


async def test_dashboards_empty_and_role_guards(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, admin_headers = await seed_user(test_db, "Admin", "admin@appzeon.com", UserRole.ADMIN)
    _, pm_headers = await seed_user(test_db, "PM", "pm@appzeon.com", UserRole.PROJECT_MANAGER)
    _, dev_headers = await seed_user(test_db, "Dev", "dev@appzeon.com", UserRole.DEVELOPER)

    assert (await client.get("/dashboard/admin")).status_code == 401
    assert (await client.get("/dashboard/admin", headers=pm_headers)).status_code == 403
    assert (await client.get("/dashboard/admin", headers=dev_headers)).status_code == 403
    assert (await client.get("/dashboard/manager", headers=admin_headers)).status_code == 403
    assert (await client.get("/dashboard/manager", headers=dev_headers)).status_code == 403
    assert (await client.get("/dashboard/developer", headers=admin_headers)).status_code == 403
    assert (await client.get("/dashboard/developer", headers=pm_headers)).status_code == 403

    # Zero-task baseline returns 0.0 completion_percentage.
    admin_dash = await client.get("/dashboard/admin", headers=admin_headers)
    assert admin_dash.status_code == 200
    assert admin_dash.json()["total_tasks"] == 0
    assert admin_dash.json()["completion_percentage"] == 0.0

    mgr_dash = await client.get("/dashboard/manager", headers=pm_headers)
    assert mgr_dash.status_code == 200
    assert mgr_dash.json()["total_projects"] == 0
    assert mgr_dash.json()["completion_percentage"] == 0.0


async def test_dashboards_aggregate_real_data_per_role(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, admin_headers = await seed_user(test_db, "Admin", "admin@appzeon.com", UserRole.ADMIN)
    pm1_id, pm1_headers = await seed_user(test_db, "PM One", "pm1@appzeon.com", UserRole.PROJECT_MANAGER)
    pm2_id, pm2_headers = await seed_user(test_db, "PM Two", "pm2@appzeon.com", UserRole.PROJECT_MANAGER)
    dev1_id, dev1_headers = await seed_user(test_db, "Dev One", "dev1@appzeon.com", UserRole.DEVELOPER)
    dev2_id, _ = await seed_user(test_db, "Dev Two", "dev2@appzeon.com", UserRole.DEVELOPER)

    now = utc_now()
    p1 = (
        await client.post(
            "/projects",
            headers=admin_headers,
            json={
                "name": "Project Alpha",
                "status": "Active",
                "start_date": (now - timedelta(days=10)).isoformat(),
                "end_date": (now + timedelta(days=20)).isoformat(),
                "manager_id": pm1_id,
                "member_ids": [dev1_id, dev2_id],
            },
        )
    ).json()
    p2 = (
        await client.post(
            "/projects",
            headers=admin_headers,
            json={
                "name": "Project Beta",
                "status": "Active",
                "start_date": (now - timedelta(days=10)).isoformat(),
                "end_date": (now + timedelta(days=20)).isoformat(),
                "manager_id": pm2_id,
                "member_ids": [dev2_id],
            },
        )
    ).json()

    # PM1 tasks: 1 overdue Pending (Dev1), 1 In Progress (Dev1), 1 Completed (Dev2).
    await client.post(
        "/tasks",
        headers=pm1_headers,
        json={
            "title": "Overdue task",
            "project_id": p1["id"],
            "assigned_to": dev1_id,
            "priority": "Critical",
            "status": "Pending",
            "start_date": (now - timedelta(days=5)).isoformat(),
            "due_date": (now - timedelta(days=1)).isoformat(),
        },
    )
    await client.post(
        "/tasks",
        headers=pm1_headers,
        json={
            "title": "Active task",
            "project_id": p1["id"],
            "assigned_to": dev1_id,
            "priority": "High",
            "status": "In Progress",
            "start_date": now.isoformat(),
            "due_date": (now + timedelta(days=3)).isoformat(),
        },
    )
    await client.post(
        "/tasks",
        headers=pm1_headers,
        json={
            "title": "Done task",
            "project_id": p1["id"],
            "assigned_to": dev2_id,
            "priority": "Low",
            "status": "Completed",
            "start_date": (now - timedelta(days=6)).isoformat(),
            "due_date": (now - timedelta(days=2)).isoformat(),
        },
    )
    # PM2 task: 1 In Review (Dev2).
    await client.post(
        "/tasks",
        headers=pm2_headers,
        json={
            "title": "Beta review task",
            "project_id": p2["id"],
            "assigned_to": dev2_id,
            "priority": "Medium",
            "status": "In Review",
            "start_date": now.isoformat(),
            "due_date": (now + timedelta(days=4)).isoformat(),
        },
    )

    # Admin sees all 2 projects, 4 tasks (1 completed = 25.0%, 1 overdue).
    admin_data = (await client.get("/dashboard/admin", headers=admin_headers)).json()
    assert admin_data["total_projects"] == 2
    assert admin_data["total_tasks"] == 4
    assert admin_data["pending"] == 1
    assert admin_data["in_progress"] == 1
    assert admin_data["in_review"] == 1
    assert admin_data["completed"] == 1
    assert admin_data["overdue"] == 1
    assert admin_data["completion_percentage"] == 25.0
    assert {row["name"]: row["count"] for row in admin_data["tasks_per_project"]} == {
        "Project Alpha": 3,
        "Project Beta": 1,
    }
    assert {row["name"]: row["count"] for row in admin_data["tasks_per_developer"]} == {
        "Dev One": 2,
        "Dev Two": 2,
    }

    # PM1 sees only Project Alpha (3 tasks, 1 completed = 33.3%, 1 overdue).
    pm1_data = (await client.get("/dashboard/manager", headers=pm1_headers)).json()
    assert pm1_data["total_projects"] == 1
    assert pm1_data["total_tasks"] == 3
    assert pm1_data["completed"] == 1
    assert pm1_data["overdue"] == 1
    assert pm1_data["completion_percentage"] == 33.3
    assert {row["name"]: row["count"] for row in pm1_data["tasks_per_developer"]} == {
        "Dev One": 2,
        "Dev Two": 1,
    }

    # Dev1 sees only 2 assigned tasks (0 completed = 0.0%, 1 overdue) and 2 upcoming deadlines.
    dev1_data = (await client.get("/dashboard/developer", headers=dev1_headers)).json()
    assert dev1_data["total_projects"] == 1
    assert dev1_data["total_tasks"] == 2
    assert dev1_data["pending"] == 1
    assert dev1_data["in_progress"] == 1
    assert dev1_data["completed"] == 0
    assert dev1_data["overdue"] == 1
    assert dev1_data["completion_percentage"] == 0.0
    assert [d["title"] for d in dev1_data["upcoming_deadlines"]] == [
        "Overdue task",
        "Active task",
    ]
    assert dev1_data["upcoming_deadlines"][0]["is_overdue"] is True
    assert dev1_data["upcoming_deadlines"][1]["is_overdue"] is False
