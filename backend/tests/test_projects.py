from datetime import timedelta

from httpx import AsyncClient
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models import UserRole
from app.utils.object_id import utc_now
from tests.conftest import seed_user


async def test_project_crud_and_cascade_task_delete(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, admin_headers = await seed_user(test_db, "Admin", "admin@appzeon.com", UserRole.ADMIN)
    pm_id, pm_headers = await seed_user(test_db, "PM Priya", "pm@appzeon.com", UserRole.PROJECT_MANAGER)
    dev_id, _ = await seed_user(test_db, "Dev Ananya", "dev@appzeon.com", UserRole.DEVELOPER)

    now = utc_now()
    create_resp = await client.post(
        "/projects",
        headers=admin_headers,
        json={
            "name": "Portal V2",
            "description": "Upgrade portal UI",
            "status": "Active",
            "start_date": now.isoformat(),
            "end_date": (now + timedelta(days=14)).isoformat(),
            "manager_id": pm_id,
            "member_ids": [dev_id],
        },
    )
    assert create_resp.status_code == 201
    proj = create_resp.json()
    project_id = proj["id"]
    assert proj["manager_name"] == "PM Priya"
    assert proj["members"] == [{"id": dev_id, "name": "Dev Ananya"}]

    # Create a task inside the project so we can verify cascade delete.
    task_resp = await client.post(
        "/tasks",
        headers=pm_headers,
        json={
            "title": "Build header",
            "project_id": project_id,
            "assigned_to": dev_id,
            "start_date": now.isoformat(),
            "due_date": (now + timedelta(days=3)).isoformat(),
        },
    )
    assert task_resp.status_code == 201

    del_resp = await client.delete(f"/projects/{project_id}", headers=admin_headers)
    assert del_resp.status_code == 204
    assert (await client.get(f"/projects/{project_id}", headers=admin_headers)).status_code == 404
    assert await test_db["tasks"].count_documents({}) == 0


async def test_project_validation_and_role_access(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, admin_headers = await seed_user(test_db, "Admin", "admin@appzeon.com", UserRole.ADMIN)
    pm1_id, pm1_headers = await seed_user(test_db, "PM One", "pm1@appzeon.com", UserRole.PROJECT_MANAGER)
    pm2_id, pm2_headers = await seed_user(test_db, "PM Two", "pm2@appzeon.com", UserRole.PROJECT_MANAGER)
    dev1_id, dev1_headers = await seed_user(test_db, "Dev One", "dev1@appzeon.com", UserRole.DEVELOPER)
    dev2_id, dev2_headers = await seed_user(test_db, "Dev Two", "dev2@appzeon.com", UserRole.DEVELOPER)

    now = utc_now()
    assert (await client.get("/projects")).status_code == 401

    # Developer cannot create a project.
    dev_create = await client.post(
        "/projects",
        headers=dev1_headers,
        json={
            "name": "Unauthorized Project",
            "start_date": now.isoformat(),
            "end_date": (now + timedelta(days=5)).isoformat(),
            "manager_id": pm1_id,
        },
    )
    assert dev_create.status_code == 403

    # Invalid dates and invalid enum return 422.
    bad_dates = await client.post(
        "/projects",
        headers=admin_headers,
        json={
            "name": "Bad Dates",
            "start_date": now.isoformat(),
            "end_date": (now - timedelta(days=1)).isoformat(),
            "manager_id": pm1_id,
        },
    )
    assert bad_dates.status_code == 422

    bad_enum = await client.post(
        "/projects",
        headers=admin_headers,
        json={
            "name": "Bad Status",
            "status": "Archived",
            "start_date": now.isoformat(),
            "end_date": (now + timedelta(days=5)).isoformat(),
            "manager_id": pm1_id,
        },
    )
    assert bad_enum.status_code == 422

    # Non-PM cannot be manager_id.
    bad_mgr = await client.post(
        "/projects",
        headers=admin_headers,
        json={
            "name": "Bad Manager",
            "start_date": now.isoformat(),
            "end_date": (now + timedelta(days=5)).isoformat(),
            "manager_id": dev1_id,
        },
    )
    assert bad_mgr.status_code == 400

    p1 = (
        await client.post(
            "/projects",
            headers=admin_headers,
            json={
                "name": "Alpha Project",
                "status": "Active",
                "start_date": now.isoformat(),
                "end_date": (now + timedelta(days=10)).isoformat(),
                "manager_id": pm1_id,
                "member_ids": [dev1_id],
            },
        )
    ).json()
    p2 = (
        await client.post(
            "/projects",
            headers=admin_headers,
            json={
                "name": "Beta Project",
                "status": "Planning",
                "start_date": now.isoformat(),
                "end_date": (now + timedelta(days=15)).isoformat(),
                "manager_id": pm2_id,
                "member_ids": [dev2_id],
            },
        )
    ).json()

    # PM2 cannot view or edit PM1's project.
    assert (await client.get(f"/projects/{p1['id']}", headers=pm2_headers)).status_code == 404
    assert (
        await client.put(f"/projects/{p1['id']}", headers=pm2_headers, json={"name": "Hijack"})
    ).status_code == 404

    # PM1 can update members on own project, but cannot reassign manager_id.
    pm1_add_dev = await client.put(
        f"/projects/{p1['id']}",
        headers=pm1_headers,
        json={"member_ids": [dev1_id, dev2_id]},
    )
    assert pm1_add_dev.status_code == 200
    assert set(pm1_add_dev.json()["member_ids"]) == {dev1_id, dev2_id}

    pm1_reassign = await client.put(
        f"/projects/{p1['id']}",
        headers=pm1_headers,
        json={"manager_id": pm2_id},
    )
    assert pm1_reassign.status_code == 403

    # Developer1 cannot view Beta Project (not a member -> 404) or edit Alpha (403).
    assert (await client.get(f"/projects/{p2['id']}", headers=dev1_headers)).status_code == 404
    assert (
        await client.put(f"/projects/{p1['id']}", headers=dev1_headers, json={"name": "Nope"})
    ).status_code == 403

    # Pagination check for Admin.
    page1 = await client.get("/projects?page=1&page_size=1&sort_by=name&sort_order=asc", headers=admin_headers)
    assert page1.status_code == 200
    assert page1.json()["total"] == 2
    assert len(page1.json()["items"]) == 1
    assert page1.json()["items"][0]["name"] == "Alpha Project"
