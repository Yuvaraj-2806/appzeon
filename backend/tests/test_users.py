from httpx import AsyncClient
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models import UserRole
from tests.conftest import seed_user


async def test_admin_user_crud_and_filters(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, admin_headers = await seed_user(test_db, "Super Admin", "super@appzeon.com", UserRole.ADMIN)

    created = await client.post(
        "/users",
        headers=admin_headers,
        json={
            "name": "Deepa Menon",
            "email": "deepa@appzeon.com",
            "password": "Password123",
            "role": "project_manager",
        },
    )
    assert created.status_code == 201
    user_id = created.json()["id"]
    assert created.json()["role"] == "project_manager"

    listed = await client.get(
        "/users?search=Deepa&role=project_manager&page=1&page_size=5",
        headers=admin_headers,
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["email"] == "deepa@appzeon.com"

    fetched = await client.get(f"/users/{user_id}", headers=admin_headers)
    assert fetched.status_code == 200

    updated = await client.put(
        f"/users/{user_id}",
        headers=admin_headers,
        json={"role": "developer", "is_active": False},
    )
    assert updated.status_code == 200
    assert updated.json()["role"] == "developer"
    assert updated.json()["is_active"] is False

    deleted = await client.delete(f"/users/{user_id}", headers=admin_headers)
    assert deleted.status_code == 204
    assert (await client.get(f"/users/{user_id}", headers=admin_headers)).status_code == 404


async def test_admin_cannot_deactivate_or_delete_self(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    admin_id, admin_headers = await seed_user(
        test_db, "Self Admin", "selfadmin@appzeon.com", UserRole.ADMIN
    )

    deact = await client.put(
        f"/users/{admin_id}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert deact.status_code == 400

    delete_self = await client.delete(f"/users/{admin_id}", headers=admin_headers)
    assert delete_self.status_code == 400


async def test_user_endpoints_role_guards_and_developers_list(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    _, pm_headers = await seed_user(test_db, "PM One", "pm1@appzeon.com", UserRole.PROJECT_MANAGER)
    _, dev_headers = await seed_user(test_db, "Dev One", "dev1@appzeon.com", UserRole.DEVELOPER)

    assert (await client.get("/users", headers=pm_headers)).status_code == 403
    assert (await client.get("/users", headers=dev_headers)).status_code == 403

    pm_devs = await client.get("/users/developers", headers=pm_headers)
    assert pm_devs.status_code == 200
    assert len(pm_devs.json()) == 1
    assert set(pm_devs.json()[0].keys()) == {"id", "name"}

    dev_devs = await client.get("/users/developers", headers=dev_headers)
    assert dev_devs.status_code == 403

    _, admin_headers = await seed_user(test_db, "Admin Two", "admin2@appzeon.com", UserRole.ADMIN)
    assert (await client.get("/users/bad-id", headers=admin_headers)).status_code == 400
