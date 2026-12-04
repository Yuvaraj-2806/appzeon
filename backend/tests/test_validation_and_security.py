import json
from datetime import timedelta

from httpx import AsyncClient

from app.utils.object_id import utc_now


async def test_invalid_inputs_and_pagination_limits(
    client: AsyncClient,
    seeded_users: dict[str, dict],
    sample_project: dict[str, str],
    sample_task: dict[str, str],
) -> None:
    admin_h = seeded_users["admin"]["headers"]
    pm1_h = seeded_users["pm1"]["headers"]
    dev1_h = seeded_users["dev1"]["headers"]
    now = utc_now()

    # Partial update with end_date/due_date earlier than existing start_date returns 400.
    assert (
        await client.put(
            f"/projects/{sample_project['id']}",
            headers=admin_h,
            json={"end_date": (now - timedelta(days=30)).isoformat()},
        )
    ).status_code == 400

    assert (
        await client.put(
            f"/tasks/{sample_task['id']}",
            headers=pm1_h,
            json={"due_date": (now - timedelta(days=30)).isoformat()},
        )
    ).status_code == 400

    # Invalid enum on user creation.
    assert (
        await client.post(
            "/users",
            headers=admin_h,
            json={
                "name": "Invalid Role",
                "email": "badrole@appzeon.com",
                "password": "Password123",
                "role": "owner",
            },
        )
    ).status_code == 422

    # Empty or too-long fields rejected with 422.
    assert (
        await client.post(
            "/projects",
            headers=admin_h,
            json={
                "name": "   ",
                "start_date": now.isoformat(),
                "end_date": (now + timedelta(days=5)).isoformat(),
                "manager_id": seeded_users["pm1"]["id"],
            },
        )
    ).status_code == 422
    assert (
        await client.post(
            "/projects",
            headers=admin_h,
            json={
                "name": "x" * 151,
                "start_date": now.isoformat(),
                "end_date": (now + timedelta(days=5)).isoformat(),
                "manager_id": seeded_users["pm1"]["id"],
            },
        )
    ).status_code == 422
    assert (
        await client.post(
            "/tasks",
            headers=pm1_h,
            json={
                "title": "y" * 201,
                "project_id": sample_project["id"],
                "start_date": now.isoformat(),
                "due_date": (now + timedelta(days=2)).isoformat(),
            },
        )
    ).status_code == 422
    assert (
        await client.post(
            f"/tasks/{sample_task['id']}/comments",
            headers=dev1_h,
            json={"content": "z" * 1001},
        )
    ).status_code == 422

    # Invalid ObjectId returns clean 400 across all resource routes.
    for path in (
        "/users/not-an-id",
        "/projects/not-an-id",
        "/tasks/not-an-id",
        "/tasks/not-an-id/comments",
        "/tasks/not-an-id/activity",
        "/activity?project_id=not-an-id",
    ):
        resp = await client.get(path, headers=admin_h)
        assert resp.status_code == 400
        assert resp.json()["code"] == "bad_request"

    # page_size above max (100) rejected with 422.
    for path in (
        "/users?page_size=101",
        "/projects?page_size=101",
        "/tasks?page_size=101",
        f"/tasks/{sample_task['id']}/comments?page_size=101",
        f"/tasks/{sample_task['id']}/activity?page_size=101",
        "/activity?page_size=101",
    ):
        assert (await client.get(path, headers=admin_h)).status_code == 422


async def test_password_hash_never_exposed_in_responses(
    client: AsyncClient,
    seeded_users: dict[str, dict],
    sample_project: dict[str, str],
    sample_task: dict[str, str],
) -> None:
    admin_h = seeded_users["admin"]["headers"]
    dev1_h = seeded_users["dev1"]["headers"]

    await client.post(
        f"/tasks/{sample_task['id']}/comments",
        headers=dev1_h,
        json={"content": "Checking response payload"},
    )
    await client.patch(
        f"/tasks/{sample_task['id']}/status",
        headers=dev1_h,
        json={"status": "In Progress"},
    )

    endpoints = [
        ("/auth/me", admin_h),
        ("/users", admin_h),
        (f"/users/{seeded_users['dev1']['id']}", admin_h),
        (f"/projects/{sample_project['id']}", admin_h),
        (f"/tasks/{sample_task['id']}", admin_h),
        (f"/tasks/{sample_task['id']}/comments", admin_h),
        (f"/tasks/{sample_task['id']}/activity", admin_h),
        ("/activity", admin_h),
    ]
    for path, headers in endpoints:
        resp = await client.get(path, headers=headers)
        assert resp.status_code == 200
        assert "password_hash" not in json.dumps(resp.json())


async def test_list_search_filters_and_sorting(
    client: AsyncClient,
    seeded_users: dict[str, dict],
    sample_project: dict[str, str],
    sample_task: dict[str, str],
) -> None:
    admin_h = seeded_users["admin"]["headers"]
    now = utc_now()

    proj_filtered = await client.get(
        f"/projects?search=Fixture&status=Active&manager_id={seeded_users['pm1']['id']}"
        f"&start_from={(now - timedelta(days=10)).date().isoformat()}"
        f"&end_to={(now + timedelta(days=30)).date().isoformat()}",
        headers=admin_h,
    )
    assert proj_filtered.status_code == 200
    assert proj_filtered.json()["total"] == 1

    tasks_filtered = await client.get(
        f"/tasks?search=Fixture&status=Pending&priority=High"
        f"&project_id={sample_project['id']}&assigned_to={seeded_users['dev1']['id']}"
        f"&overdue=false&sort_by=due_date&sort_order=desc",
        headers=admin_h,
    )
    assert tasks_filtered.status_code == 200
    assert tasks_filtered.json()["total"] == 1
    assert tasks_filtered.json()["items"][0]["id"] == sample_task["id"]
