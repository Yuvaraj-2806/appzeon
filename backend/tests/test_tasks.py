from datetime import timedelta

from httpx import AsyncClient
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models import UserRole
from app.utils.object_id import utc_now
from tests.conftest import seed_user


async def _create_project_for_test(
    client: AsyncClient,
    admin_headers: dict[str, str],
    pm_id: str,
    member_ids: list[str],
    name: str = "Core API Project",
) -> str:
    now = utc_now()
    resp = await client.post(
        "/projects",
        headers=admin_headers,
        json={
            "name": name,
            "status": "Active",
            "start_date": (now - timedelta(days=10)).isoformat(),
            "end_date": (now + timedelta(days=20)).isoformat(),
            "manager_id": pm_id,
            "member_ids": member_ids,
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


async def test_task_crud_assignment_and_validation(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, admin_headers = await seed_user(test_db, "Admin", "admin@appzeon.com", UserRole.ADMIN)
    pm_id, pm_headers = await seed_user(test_db, "PM", "pm@appzeon.com", UserRole.PROJECT_MANAGER)
    member_id, _ = await seed_user(test_db, "Member Dev", "member@appzeon.com", UserRole.DEVELOPER)
    outsider_id, _ = await seed_user(test_db, "Outsider Dev", "outsider@appzeon.com", UserRole.DEVELOPER)

    project_id = await _create_project_for_test(client, admin_headers, pm_id, [member_id])
    now = utc_now()

    # Assigning a non-member developer is rejected.
    non_member_task = await client.post(
        "/tasks",
        headers=pm_headers,
        json={
            "title": "Restricted assignment",
            "project_id": project_id,
            "assigned_to": outsider_id,
            "start_date": now.isoformat(),
            "due_date": (now + timedelta(days=2)).isoformat(),
        },
    )
    assert non_member_task.status_code == 400

    # Invalid dates & invalid priority enum rejected with 422.
    assert (
        await client.post(
            "/tasks",
            headers=pm_headers,
            json={
                "title": "Bad due date",
                "project_id": project_id,
                "start_date": now.isoformat(),
                "due_date": (now - timedelta(days=1)).isoformat(),
            },
        )
    ).status_code == 422

    assert (
        await client.post(
            "/tasks",
            headers=pm_headers,
            json={
                "title": "Bad enum",
                "project_id": project_id,
                "priority": "Urgent",
                "start_date": now.isoformat(),
                "due_date": (now + timedelta(days=1)).isoformat(),
            },
        )
    ).status_code == 422

    # Valid task creation and update.
    created = await client.post(
        "/tasks",
        headers=pm_headers,
        json={
            "title": "Implement JWT middleware",
            "description": "Validate tokens",
            "project_id": project_id,
            "assigned_to": member_id,
            "priority": "High",
            "start_date": now.isoformat(),
            "due_date": (now + timedelta(days=5)).isoformat(),
        },
    )
    assert created.status_code == 201
    task = created.json()
    assert task["project_name"] == "Core API Project"
    assert task["assigned_to_name"] == "Member Dev"
    assert task["is_overdue"] is False

    updated = await client.put(
        f"/tasks/{task['id']}",
        headers=pm_headers,
        json={"priority": "Critical", "title": "Implement JWT guard"},
    )
    assert updated.status_code == 200
    assert updated.json()["priority"] == "Critical"
    assert updated.json()["title"] == "Implement JWT guard"

    deleted = await client.delete(f"/tasks/{task['id']}", headers=pm_headers)
    assert deleted.status_code == 204
    assert (await client.get(f"/tasks/{task['id']}", headers=pm_headers)).status_code == 404


async def test_task_authorization_and_status_workflow(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, admin_headers = await seed_user(test_db, "Admin", "admin@appzeon.com", UserRole.ADMIN)
    pm1_id, pm1_headers = await seed_user(test_db, "PM One", "pm1@appzeon.com", UserRole.PROJECT_MANAGER)
    pm2_id, pm2_headers = await seed_user(test_db, "PM Two", "pm2@appzeon.com", UserRole.PROJECT_MANAGER)
    dev1_id, dev1_headers = await seed_user(test_db, "Dev One", "dev1@appzeon.com", UserRole.DEVELOPER)
    dev2_id, dev2_headers = await seed_user(test_db, "Dev Two", "dev2@appzeon.com", UserRole.DEVELOPER)

    proj1_id = await _create_project_for_test(client, admin_headers, pm1_id, [dev1_id, dev2_id], "Proj 1")
    await _create_project_for_test(client, admin_headers, pm2_id, [dev2_id], "Proj 2")
    now = utc_now()

    assert (await client.get("/tasks")).status_code == 401

    task_id = (
        await client.post(
            "/tasks",
            headers=pm1_headers,
            json={
                "title": "Dev1 Task",
                "project_id": proj1_id,
                "assigned_to": dev1_id,
                "start_date": now.isoformat(),
                "due_date": (now + timedelta(days=4)).isoformat(),
            },
        )
    ).json()["id"]

    # Dev2 cannot see Dev1's task (404), PM2 cannot touch PM1's task (404).
    assert (await client.get(f"/tasks/{task_id}", headers=dev2_headers)).status_code == 404
    assert (await client.get(f"/tasks/{task_id}", headers=pm2_headers)).status_code == 404

    # Dev1 cannot edit fields or delete.
    assert (
        await client.put(f"/tasks/{task_id}", headers=dev1_headers, json={"title": "Edited"})
    ).status_code == 403
    assert (await client.delete(f"/tasks/{task_id}", headers=dev1_headers)).status_code == 403

    # Dev1 cannot set status to Completed directly.
    assert (
        await client.patch(
            f"/tasks/{task_id}/status",
            headers=dev1_headers,
            json={"status": "Completed"},
        )
    ).status_code == 403

    # Dev1 moves Pending -> In Progress -> In Review.
    in_prog = await client.patch(
        f"/tasks/{task_id}/status",
        headers=dev1_headers,
        json={"status": "In Progress"},
    )
    assert in_prog.status_code == 200
    assert in_prog.json()["status"] == "In Progress"

    in_rev = await client.patch(
        f"/tasks/{task_id}/status",
        headers=dev1_headers,
        json={"status": "In Review"},
    )
    assert in_rev.status_code == 200
    assert in_rev.json()["status"] == "In Review"

    # Dev1 cannot move task back from In Review.
    assert (
        await client.patch(
            f"/tasks/{task_id}/status",
            headers=dev1_headers,
            json={"status": "In Progress"},
        )
    ).status_code == 403

    # PM1 can send it back or mark Completed.
    sent_back = await client.patch(
        f"/tasks/{task_id}/status",
        headers=pm1_headers,
        json={"status": "In Progress"},
    )
    assert sent_back.status_code == 200
    assert sent_back.json()["status"] == "In Progress"

    completed = await client.patch(
        f"/tasks/{task_id}/status",
        headers=pm1_headers,
        json={"status": "Completed"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "Completed"


async def test_task_overdue_filter_and_pagination(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, admin_headers = await seed_user(test_db, "Admin", "admin@appzeon.com", UserRole.ADMIN)
    pm_id, pm_headers = await seed_user(test_db, "PM", "pm@appzeon.com", UserRole.PROJECT_MANAGER)
    dev_id, dev_headers = await seed_user(test_db, "Dev", "dev@appzeon.com", UserRole.DEVELOPER)
    project_id = await _create_project_for_test(client, admin_headers, pm_id, [dev_id])
    now = utc_now()

    # Overdue task (past due_date, Pending).
    await client.post(
        "/tasks",
        headers=pm_headers,
        json={
            "title": "Overdue migration fix",
            "project_id": project_id,
            "assigned_to": dev_id,
            "priority": "Critical",
            "status": "Pending",
            "start_date": (now - timedelta(days=7)).isoformat(),
            "due_date": (now - timedelta(days=1)).isoformat(),
        },
    )
    # Past due_date but Completed -> NOT overdue.
    await client.post(
        "/tasks",
        headers=pm_headers,
        json={
            "title": "Completed past task",
            "project_id": project_id,
            "assigned_to": dev_id,
            "status": "Completed",
            "start_date": (now - timedelta(days=7)).isoformat(),
            "due_date": (now - timedelta(days=2)).isoformat(),
        },
    )
    # Future due_date -> NOT overdue.
    await client.post(
        "/tasks",
        headers=pm_headers,
        json={
            "title": "Upcoming UI polish",
            "project_id": project_id,
            "assigned_to": dev_id,
            "status": "In Progress",
            "start_date": now.isoformat(),
            "due_date": (now + timedelta(days=5)).isoformat(),
        },
    )

    overdue_resp = await client.get("/tasks?overdue=true", headers=dev_headers)
    assert overdue_resp.status_code == 200
    assert overdue_resp.json()["total"] == 1
    assert overdue_resp.json()["items"][0]["title"] == "Overdue migration fix"
    assert overdue_resp.json()["items"][0]["is_overdue"] is True

    paged = await client.get(
        "/tasks?page=1&page_size=2&sort_by=due_date&sort_order=asc",
        headers=dev_headers,
    )
    assert paged.status_code == 200
    assert paged.json()["total"] == 3
    assert len(paged.json()["items"]) == 2
    assert paged.json()["items"][0]["title"] == "Completed past task"
