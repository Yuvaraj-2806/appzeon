import pytest
from httpx import AsyncClient


@pytest.mark.parametrize(
    ("method", "path", "role"),
    [
        ("GET", "/users", "pm1"),
        ("GET", "/users", "dev1"),
        ("POST", "/users", "pm1"),
        ("POST", "/users", "dev1"),
        ("GET", "/users/{user_id}", "pm1"),
        ("GET", "/users/{user_id}", "dev1"),
        ("PUT", "/users/{user_id}", "pm1"),
        ("PUT", "/users/{user_id}", "dev1"),
        ("DELETE", "/users/{user_id}", "pm1"),
        ("DELETE", "/users/{user_id}", "dev1"),
        ("GET", "/users/developers", "dev1"),
        ("POST", "/projects", "pm1"),
        ("POST", "/projects", "dev1"),
        ("PUT", "/projects/{project_id}", "dev1"),
        ("DELETE", "/projects/{project_id}", "pm1"),
        ("DELETE", "/projects/{project_id}", "dev1"),
        ("POST", "/tasks", "dev1"),
        ("PUT", "/tasks/{task_id}", "dev1"),
        ("DELETE", "/tasks/{task_id}", "dev1"),
        ("GET", "/activity", "pm1"),
        ("GET", "/activity", "dev1"),
        ("GET", "/dashboard/admin", "pm1"),
        ("GET", "/dashboard/admin", "dev1"),
        ("GET", "/dashboard/manager", "admin"),
        ("GET", "/dashboard/manager", "dev1"),
        ("GET", "/dashboard/developer", "admin"),
        ("GET", "/dashboard/developer", "pm1"),
    ],
)
async def test_role_restricted_endpoints_return_403(
    client: AsyncClient,
    seeded_users: dict[str, dict],
    sample_project: dict[str, str],
    sample_task: dict[str, str],
    method: str,
    path: str,
    role: str,
) -> None:
    resolved_path = path.format(
        user_id=seeded_users["dev2"]["id"],
        project_id=sample_project["id"],
        task_id=sample_task["id"],
    )
    payload = {}
    if method in ("POST", "PUT"):
        payload = {"name": "Blocked"}

    resp = await client.request(
        method,
        resolved_path,
        headers=seeded_users[role]["headers"],
        json=payload if method in ("POST", "PUT") else None,
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "forbidden"


async def test_developer_cannot_access_other_developers_task_idor(
    client: AsyncClient,
    seeded_users: dict[str, dict],
    sample_task: dict[str, str],
) -> None:
    dev1_h = seeded_users["dev1"]["headers"]
    dev2_h = seeded_users["dev2"]["headers"]
    task_id = sample_task["id"]

    # Seed a comment on dev1's task so comment delete/list IDOR can also be checked.
    comment_resp = await client.post(
        f"/tasks/{task_id}/comments",
        headers=dev1_h,
        json={"content": "Dev1 note"},
    )
    assert comment_resp.status_code == 201
    comment_id = comment_resp.json()["id"]

    # Dev2 changing task_id to Dev1's task gets 404 on readable/actionable endpoints, 403 on PM/Admin-only edits.
    assert (await client.get(f"/tasks/{task_id}", headers=dev2_h)).status_code == 404
    assert (
        await client.patch(
            f"/tasks/{task_id}/status",
            headers=dev2_h,
            json={"status": "In Progress"},
        )
    ).status_code == 404
    assert (await client.get(f"/tasks/{task_id}/comments", headers=dev2_h)).status_code == 404
    assert (
        await client.post(
            f"/tasks/{task_id}/comments",
            headers=dev2_h,
            json={"content": "Unauthorized comment"},
        )
    ).status_code == 404
    assert (
        await client.delete(f"/tasks/{task_id}/comments/{comment_id}", headers=dev2_h)
    ).status_code == 404
    assert (await client.get(f"/tasks/{task_id}/activity", headers=dev2_h)).status_code == 404

    assert (
        await client.put(f"/tasks/{task_id}", headers=dev2_h, json={"title": "Tampered"})
    ).status_code == 403
    assert (await client.delete(f"/tasks/{task_id}", headers=dev2_h)).status_code == 403


async def test_pm_cannot_access_other_pms_project_or_task_idor(
    client: AsyncClient,
    seeded_users: dict[str, dict],
    sample_project: dict[str, str],
    sample_task: dict[str, str],
) -> None:
    pm1_h = seeded_users["pm1"]["headers"]
    pm2_h = seeded_users["pm2"]["headers"]
    project_id = sample_project["id"]
    task_id = sample_task["id"]

    comment_resp = await client.post(
        f"/tasks/{task_id}/comments",
        headers=pm1_h,
        json={"content": "PM1 note"},
    )
    assert comment_resp.status_code == 201
    comment_id = comment_resp.json()["id"]

    # PM2 targeting PM1's project gets 404 on read and write.
    assert (await client.get(f"/projects/{project_id}", headers=pm2_h)).status_code == 404
    assert (
        await client.put(f"/projects/{project_id}", headers=pm2_h, json={"name": "Hijacked"})
    ).status_code == 404

    # PM2 targeting PM1's task gets 404 across every method.
    assert (await client.get(f"/tasks/{task_id}", headers=pm2_h)).status_code == 404
    assert (
        await client.put(f"/tasks/{task_id}", headers=pm2_h, json={"title": "Hijacked"})
    ).status_code == 404
    assert (
        await client.patch(
            f"/tasks/{task_id}/status",
            headers=pm2_h,
            json={"status": "Completed"},
        )
    ).status_code == 404
    assert (await client.delete(f"/tasks/{task_id}", headers=pm2_h)).status_code == 404
    assert (await client.get(f"/tasks/{task_id}/comments", headers=pm2_h)).status_code == 404
    assert (
        await client.post(
            f"/tasks/{task_id}/comments",
            headers=pm2_h,
            json={"content": "PM2 intrusion"},
        )
    ).status_code == 404
    assert (
        await client.delete(f"/tasks/{task_id}/comments/{comment_id}", headers=pm2_h)
    ).status_code == 404
    assert (await client.get(f"/tasks/{task_id}/activity", headers=pm2_h)).status_code == 404
