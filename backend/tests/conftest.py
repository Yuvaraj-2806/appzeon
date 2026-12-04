import os
from collections.abc import AsyncGenerator
from datetime import timedelta

import pytest
from fastapi import Depends
from httpx import ASGITransport, AsyncClient
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

os.environ["MONGODB_DB_NAME"] = "appzeon_test"

from app.core.config import get_settings  # noqa: E402
from app.core.database import ensure_collections_and_indexes, get_database  # noqa: E402
from app.core.dependencies import require_roles  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import ProjectDocument, ProjectStatus, TaskDocument, TaskPriority, TaskStatus, UserDocument, UserRole  # noqa: E402
from app.schemas.auth import UserResponse  # noqa: E402
from app.utils.object_id import utc_now  # noqa: E402

get_settings.cache_clear()


@app.get("/_test/admin-only", include_in_schema=False)
async def _test_admin_only(
    current_user: UserResponse = Depends(require_roles(UserRole.ADMIN)),
) -> dict[str, str]:
    return {"status": "ok", "user_id": current_user.id}


@pytest.fixture
async def test_db() -> AsyncGenerator[AsyncIOMotorDatabase, None]:
    """Provide a clean appzeon_test MongoDB database per test and drop it afterwards."""
    settings = get_settings()
    client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
    db = client["appzeon_test"]
    await client.drop_database("appzeon_test")
    await ensure_collections_and_indexes(db)

    now = utc_now()
    admin_user = UserDocument(
        name="Test Admin",
        email="admin@test.appzeon.com",
        password_hash=hash_password("AdminPass123"),
        role=UserRole.ADMIN,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    await db["users"].insert_one(admin_user.model_dump(by_alias=True))

    app.dependency_overrides[get_database] = lambda: db
    try:
        yield db
    finally:
        app.dependency_overrides.clear()
        await client.drop_database("appzeon_test")
        client.close()


@pytest.fixture
async def client(test_db: AsyncIOMotorDatabase) -> AsyncGenerator[AsyncClient, None]:
    """Return an async HTTPX client bound to the FastAPI app."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client


async def seed_user(
    db: AsyncIOMotorDatabase,
    name: str,
    email: str,
    role: UserRole,
    password: str = "Password123",
) -> tuple[str, dict[str, str]]:
    """Insert a user into appzeon_test and return (id, Authorization header)."""
    now = utc_now()
    user = UserDocument(
        name=name,
        email=email,
        password_hash=hash_password(password),
        role=role,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    await db["users"].insert_one(user.model_dump(by_alias=True))
    user_id = str(user.id)
    token = create_access_token(user_id, role.value)
    return user_id, {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def seeded_users(test_db: AsyncIOMotorDatabase) -> dict[str, dict]:
    """Seed one admin, two project managers, and two developers with auth headers."""
    admin_id, admin_h = await seed_user(test_db, "Fixture Admin", "fx.admin@appzeon.com", UserRole.ADMIN)
    pm1_id, pm1_h = await seed_user(test_db, "Fixture PM1", "fx.pm1@appzeon.com", UserRole.PROJECT_MANAGER)
    pm2_id, pm2_h = await seed_user(test_db, "Fixture PM2", "fx.pm2@appzeon.com", UserRole.PROJECT_MANAGER)
    dev1_id, dev1_h = await seed_user(test_db, "Fixture Dev1", "fx.dev1@appzeon.com", UserRole.DEVELOPER)
    dev2_id, dev2_h = await seed_user(test_db, "Fixture Dev2", "fx.dev2@appzeon.com", UserRole.DEVELOPER)
    return {
        "admin": {"id": admin_id, "headers": admin_h},
        "pm1": {"id": pm1_id, "headers": pm1_h},
        "pm2": {"id": pm2_id, "headers": pm2_h},
        "dev1": {"id": dev1_id, "headers": dev1_h},
        "dev2": {"id": dev2_id, "headers": dev2_h},
    }


@pytest.fixture
async def sample_project(
    test_db: AsyncIOMotorDatabase, seeded_users: dict[str, dict]
) -> dict[str, str]:
    """Insert a sample project managed by pm1 with dev1 as member."""
    from bson import ObjectId

    now = utc_now()
    project = ProjectDocument(
        name="Fixture Project",
        description="Shared test project",
        status=ProjectStatus.ACTIVE,
        start_date=now - timedelta(days=5),
        end_date=now + timedelta(days=20),
        manager_id=ObjectId(seeded_users["pm1"]["id"]),
        member_ids=[ObjectId(seeded_users["dev1"]["id"])],
        created_by=ObjectId(seeded_users["admin"]["id"]),
        created_at=now,
        updated_at=now,
    )
    await test_db["projects"].insert_one(project.model_dump(by_alias=True))
    return {"id": str(project.id), "name": project.name}


@pytest.fixture
async def sample_task(
    test_db: AsyncIOMotorDatabase,
    seeded_users: dict[str, dict],
    sample_project: dict[str, str],
) -> dict[str, str]:
    """Insert a sample task inside sample_project assigned to dev1."""
    from bson import ObjectId

    now = utc_now()
    task = TaskDocument(
        title="Fixture Task",
        description="Shared test task",
        project_id=ObjectId(sample_project["id"]),
        assigned_to=ObjectId(seeded_users["dev1"]["id"]),
        created_by=ObjectId(seeded_users["pm1"]["id"]),
        priority=TaskPriority.HIGH,
        status=TaskStatus.PENDING,
        start_date=now - timedelta(days=1),
        due_date=now + timedelta(days=5),
        created_at=now,
        updated_at=now,
    )
    await test_db["tasks"].insert_one(task.model_dump(by_alias=True))
    return {"id": str(task.id), "title": task.title, "project_id": sample_project["id"]}
