from datetime import timedelta

from httpx import AsyncClient
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models import UserRole
from app.utils.object_id import utc_now
from tests.conftest import seed_user


async def _setup_project_and_task(
    client: AsyncClient,
    admin_headers: dict[str, str],
    pm_id: str,
    pm_headers: dict[str, str],
    member_ids: list[str],
    assigned_to: str,
    project_name: str = "Activity Project",
    task_title: str = "Verify API payload",
) -> tuple[str, str]:
    now = utc_now()
    proj = (
        await client.post(
            "/projects",
            headers=admin_headers,
            json={
                "name": project_name,
                "status": "Active",
                "start_date": (now - timedelta(days=5)).isoformat(),
                "end_date": (now + timedelta(days=20)).isoformat(),
                "manager_id": pm_id,
                "member_ids": member_ids,
            },
        )
    ).json()
    task = (
        await client.post(
            "/tasks",
            headers=pm_headers,
            json={
                "title": task_title,
                "project_id": proj["id"],
                "assigned_to": assigned_to,
                "start_date": now.isoformat(),
                "due_date": (now + timedelta(days=4)).isoformat(),
            },
        )
    ).json()
    return proj["id"], task["id"]


async def test_comments_permissions_ordering_and_validation(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, admin_headers = await seed_user(test_db, "Admin", "admin@appzeon.com", UserRole.ADMIN)
    pm1_id, pm1_headers = await seed_user(test_db, "PM One", "pm1@appzeon.com", UserRole.PROJECT_MANAGER)
    pm2_id, pm2_headers = await seed_user(test_db, "PM Two", "pm2@appzeon.com", UserRole.PROJECT_MANAGER)
    dev1_id, dev1_headers = await seed_user(test_db, "Dev One", "dev1@appzeon.com", UserRole.DEVELOPER)
    dev2_id, dev2_headers = await seed_user(test_db, "Dev Two", "dev2@appzeon.com", UserRole.DEVELOPER)

    _, task_id = await _setup_project_and_task(
        client, admin_headers, pm1_id, pm1_headers, [dev1_id, dev2_id], dev1_id
    )

    assert (await client.get(f"/tasks/{task_id}/comments")).status_code == 401

    # Empty or whitespace comment rejected with 422.
    assert (
        await client.post(f"/tasks/{task_id}/comments", headers=dev1_headers, json={"content": "   "})
    ).status_code == 422

    # Unassigned developer and other PM get 404.
    assert (
        await client.post(f"/tasks/{task_id}/comments", headers=dev2_headers, json={"content": "Hi"})
    ).status_code == 404
    assert (
        await client.post(f"/tasks/{task_id}/comments", headers=pm2_headers, json={"content": "Hi"})
    ).status_code == 404

    # Dev1 comments, PM1 replies, Admin comments.
    c1 = await client.post(
        f"/tasks/{task_id}/comments",
        headers=dev1_headers,
        json={"content": "Working on the schema check"},
    )
    assert c1.status_code == 201
    assert c1.json()["author_name"] == "Dev One"
    assert c1.json()["author_role"] == "developer"

    c2 = await client.post(
        f"/tasks/{task_id}/comments",
        headers=pm1_headers,
        json={"content": "Let me know once ready for review"},
    )
    assert c2.status_code == 201
    assert c2.json()["author_role"] == "project_manager"

    c3 = await client.post(
        f"/tasks/{task_id}/comments",
        headers=admin_headers,
        json={"content": "Looks on track"},
    )
    assert c3.status_code == 201

    # Oldest first ordering.
    listed = await client.get(f"/tasks/{task_id}/comments", headers=dev1_headers)
    assert listed.status_code == 200
    assert listed.json()["total"] == 3
    assert [item["content"] for item in listed.json()["items"]] == [
        "Working on the schema check",
        "Let me know once ready for review",
        "Looks on track",
    ]

    # PM1 cannot delete Dev1's comment (403); Dev1 can delete own comment (204); Admin can delete PM1's (204).
    dev_comment_id = c1.json()["id"]
    pm_comment_id = c2.json()["id"]
    assert (
        await client.delete(f"/tasks/{task_id}/comments/{dev_comment_id}", headers=pm1_headers)
    ).status_code == 403
    assert (
        await client.delete(f"/tasks/{task_id}/comments/{dev_comment_id}", headers=dev1_headers)
    ).status_code == 204
    assert (
        await client.delete(f"/tasks/{task_id}/comments/{pm_comment_id}", headers=admin_headers)
    ).status_code == 204


async def test_activity_logging_on_status_assignment_and_projects(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, admin_headers = await seed_user(test_db, "Admin", "admin@appzeon.com", UserRole.ADMIN)
    pm_id, pm_headers = await seed_user(test_db, "PM Priya", "pm@appzeon.com", UserRole.PROJECT_MANAGER)
    dev1_id, dev1_headers = await seed_user(test_db, "Dev Ananya", "dev1@appzeon.com", UserRole.DEVELOPER)
    dev2_id, dev2_headers = await seed_user(test_db, "Dev Vikram", "dev2@appzeon.com", UserRole.DEVELOPER)

    proj_id, task_id = await _setup_project_and_task(
        client, admin_headers, pm_id, pm_headers, [dev1_id, dev2_id], dev1_id
    )

    # Developer updates status -> logs status_changed.
    assert (
        await client.patch(
            f"/tasks/{task_id}/status",
            headers=dev1_headers,
            json={"status": "In Progress"},
        )
    ).status_code == 200

    # PM changes assignee -> logs assignment_changed with developer names resolved.
    assert (
        await client.put(
            f"/tasks/{task_id}",
            headers=pm_headers,
            json={"assigned_to": dev2_id},
        )
    ).status_code == 200

    # Dev1 no longer assigned -> gets 404 on task activity; Dev2 can view.
    assert (await client.get(f"/tasks/{task_id}/activity", headers=dev1_headers)).status_code == 404

    task_act = await client.get(f"/tasks/{task_id}/activity", headers=dev2_headers)
    assert task_act.status_code == 200
    items = task_act.json()["items"]
    assert [i["action"] for i in items] == [
        "assignment_changed",
        "status_changed",
        "task_created",
    ]
    assert items[0]["old_value"] == "Dev Ananya"
    assert items[0]["new_value"] == "Dev Vikram"
    assert items[0]["actor_name"] == "PM Priya"

    assert items[1]["old_value"] == "Pending"
    assert items[1]["new_value"] == "In Progress"
    assert items[1]["actor_name"] == "Dev Ananya"
    assert items[1]["actor_role"] == "developer"

    # Overall /activity is Admin only.
    assert (await client.get("/activity", headers=pm_headers)).status_code == 403
    assert (await client.get("/activity", headers=dev2_headers)).status_code == 403

    # Update and delete project, then verify /activity?project_id=... includes project events.
    assert (
        await client.put(f"/projects/{proj_id}", headers=admin_headers, json={"status": "Completed"})
    ).status_code == 200
    assert (await client.delete(f"/projects/{proj_id}", headers=admin_headers)).status_code == 204

    overall = await client.get(f"/activity?project_id={proj_id}", headers=admin_headers)
    assert overall.status_code == 200
    actions = {item["action"] for item in overall.json()["items"]}
    assert {
        "project_created",
        "task_created",
        "status_changed",
        "assignment_changed",
        "project_updated",
        "project_deleted",
    }.issubset(actions)
