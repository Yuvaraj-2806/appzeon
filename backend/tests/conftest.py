import os
from collections.abc import AsyncGenerator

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
from app.models import UserDocument, UserRole  # noqa: E402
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
