from datetime import datetime, timedelta, timezone

import jwt
from httpx import AsyncClient
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings
from app.core.security import create_access_token


async def test_register_creates_developer_even_if_role_supplied(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    resp = await client.post(
        "/auth/register",
        json={
            "name": "Kiran Rao",
            "email": "Kiran.Rao@appzeon.com",
            "password": "Password123",
            "role": "admin",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "kiran.rao@appzeon.com"
    assert data["role"] == "developer"
    assert "password_hash" not in data
    assert isinstance(data["id"], str)

    stored = await test_db["users"].find_one({"email": "kiran.rao@appzeon.com"})
    assert stored is not None
    assert stored["role"] == "developer"


async def test_register_duplicate_email_returns_409(client: AsyncClient) -> None:
    payload = {
        "name": "Dev One",
        "email": "dev1@appzeon.com",
        "password": "Password123",
    }
    first = await client.post("/auth/register", json=payload)
    assert first.status_code == 201

    second = await client.post("/auth/register", json=payload)
    assert second.status_code == 409
    body = second.json()
    assert body["code"] == "conflict"
    assert "detail" in body


async def test_login_success_and_me(client: AsyncClient) -> None:
    await client.post(
        "/auth/register",
        json={"name": "Meera Sen", "email": "meera@appzeon.com", "password": "Password123"},
    )
    login_resp = await client.post(
        "/auth/login",
        json={"email": "meera@appzeon.com", "password": "Password123"},
    )
    assert login_resp.status_code == 200
    token_data = login_resp.json()
    assert token_data["token_type"] == "bearer"
    assert token_data["user"]["email"] == "meera@appzeon.com"
    assert "password_hash" not in token_data["user"]

    me_resp = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "meera@appzeon.com"


async def test_login_unknown_user_and_wrong_password(client: AsyncClient) -> None:
    unknown = await client.post(
        "/auth/login",
        json={"email": "nobody@appzeon.com", "password": "Password123"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["code"] == "unauthorized"

    wrong_pw = await client.post(
        "/auth/login",
        json={"email": "admin@test.appzeon.com", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.json()["code"] == "unauthorized"


async def test_missing_and_invalid_token_rejected(client: AsyncClient) -> None:
    missing = await client.get("/auth/me")
    assert missing.status_code == 401
    assert missing.json()["code"] == "unauthorized"

    invalid = await client.get(
        "/auth/me",
        headers={"Authorization": "Bearer not.a.valid.jwt"},
    )
    assert invalid.status_code == 401
    assert invalid.json()["code"] == "unauthorized"

    bad_sub_token = create_access_token("not-an-object-id", "developer")
    bad_sub = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {bad_sub_token}"},
    )
    assert bad_sub.status_code == 401
    assert bad_sub.json()["code"] == "unauthorized"


async def test_rbac_blocks_developer_and_allows_admin(client: AsyncClient) -> None:
    await client.post(
        "/auth/register",
        json={"name": "Dev User", "email": "dev@appzeon.com", "password": "Password123"},
    )
    dev_login = await client.post(
        "/auth/login",
        json={"email": "dev@appzeon.com", "password": "Password123"},
    )
    dev_token = dev_login.json()["access_token"]

    blocked = await client.get(
        "/_test/admin-only",
        headers={"Authorization": f"Bearer {dev_token}"},
    )
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "forbidden"

    admin_login = await client.post(
        "/auth/login",
        json={"email": "admin@test.appzeon.com", "password": "AdminPass123"},
    )
    admin_token = admin_login.json()["access_token"]

    allowed = await client.get(
        "/_test/admin-only",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert allowed.status_code == 200
    assert allowed.json()["status"] == "ok"


async def test_inactive_user_rejected_on_requests(
    client: AsyncClient, test_db: AsyncIOMotorDatabase
) -> None:
    await client.post(
        "/auth/register",
        json={"name": "Disabled Dev", "email": "disabled@appzeon.com", "password": "Password123"},
    )
    login_resp = await client.post(
        "/auth/login",
        json={"email": "disabled@appzeon.com", "password": "Password123"},
    )
    token = login_resp.json()["access_token"]

    await test_db["users"].update_one(
        {"email": "disabled@appzeon.com"},
        {"$set": {"is_active": False}},
    )

    me_resp = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 401


async def test_change_password_flow(client: AsyncClient) -> None:
    await client.post(
        "/auth/register",
        json={"name": "Sana Ali", "email": "sana@appzeon.com", "password": "OldPassword123"},
    )
    login_resp = await client.post(
        "/auth/login",
        json={"email": "sana@appzeon.com", "password": "OldPassword123"},
    )
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    bad_pw = await client.post(
        "/auth/change-password",
        headers=headers,
        json={"current_password": "WrongOldPassword", "new_password": "NewPassword123"},
    )
    assert bad_pw.status_code == 401

    ok_pw = await client.post(
        "/auth/change-password",
        headers=headers,
        json={"current_password": "OldPassword123", "new_password": "NewPassword123"},
    )
    assert ok_pw.status_code == 200

    relogin = await client.post(
        "/auth/login",
        json={"email": "sana@appzeon.com", "password": "NewPassword123"},
    )
    assert relogin.status_code == 200


async def test_expired_and_tampered_tokens_rejected(
    client: AsyncClient, seeded_users: dict[str, dict]
) -> None:
    settings = get_settings()
    now = datetime.now(timezone.utc)

    expired_token = jwt.encode(
        {
            "sub": seeded_users["dev1"]["id"],
            "role": "developer",
            "iat": now - timedelta(minutes=120),
            "exp": now - timedelta(minutes=5),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    expired_resp = await client.get(
        "/auth/me", headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert expired_resp.status_code == 401
    assert expired_resp.json()["detail"] == "Token has expired"

    tampered_token = jwt.encode(
        {
            "sub": seeded_users["dev1"]["id"],
            "role": "admin",
            "iat": now,
            "exp": now + timedelta(minutes=30),
        },
        "wrong-signing-secret-key-at-least-32-bytes",
        algorithm=settings.jwt_algorithm,
    )
    tampered_resp = await client.get(
        "/auth/me", headers={"Authorization": f"Bearer {tampered_token}"}
    )
    assert tampered_resp.status_code == 401
    assert tampered_resp.json()["code"] == "unauthorized"


async def test_admin_deactivated_user_token_and_login_rejected(
    client: AsyncClient, seeded_users: dict[str, dict]
) -> None:
    dev_id = seeded_users["dev1"]["id"]
    dev_headers = seeded_users["dev1"]["headers"]
    admin_headers = seeded_users["admin"]["headers"]

    assert (await client.get("/auth/me", headers=dev_headers)).status_code == 200

    deactivate = await client.put(
        f"/users/{dev_id}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert deactivate.status_code == 200
    assert deactivate.json()["is_active"] is False

    assert (await client.get("/auth/me", headers=dev_headers)).status_code == 401
    assert (await client.get("/tasks", headers=dev_headers)).status_code == 401
    login_blocked = await client.post(
        "/auth/login",
        json={"email": "fx.dev1@appzeon.com", "password": "Password123"},
    )
    assert login_blocked.status_code == 401


async def test_update_profile_name(
    client: AsyncClient, seeded_users: dict[str, dict]
) -> None:
    dev_h = seeded_users["dev1"]["headers"]
    resp = await client.put("/auth/me", headers=dev_h, json={"name": "Updated Dev Name"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated Dev Name"
    assert resp.json()["role"] == "developer"

    me = await client.get("/auth/me", headers=dev_h)
    assert me.status_code == 200
    assert me.json()["name"] == "Updated Dev Name"
