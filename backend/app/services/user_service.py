import re
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError

from app.core.exceptions import BadRequestException, ConflictException, NotFoundException
from app.core.security import hash_password
from app.models import UserDocument, UserRole
from app.schemas.auth import UserResponse
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserCreateRequest, UserOption, UserUpdateRequest
from app.utils.object_id import parse_object_id, utc_now
from app.utils.pagination import paginate_query


async def list_users(
    db: AsyncIOMotorDatabase,
    page: int,
    page_size: int,
    search: str | None = None,
    role: UserRole | None = None,
    is_active: bool | None = None,
) -> PaginatedResponse[UserResponse]:
    """Return paginated users filtered by search text, role, and active flag."""
    query: dict[str, Any] = {}
    if search and search.strip():
        pattern = re.escape(search.strip())
        query["$or"] = [
            {"name": {"$regex": pattern, "$options": "i"}},
            {"email": {"$regex": pattern, "$options": "i"}},
        ]
    if role is not None:
        query["role"] = role.value
    if is_active is not None:
        query["is_active"] = is_active

    docs, total = await paginate_query(
        db["users"],
        query,
        [("created_at", DESCENDING)],
        page,
        page_size,
    )
    return PaginatedResponse(
        items=[UserResponse.from_doc(doc) for doc in docs],
        total=total,
        page=page,
        page_size=page_size,
    )


async def list_developer_options(db: AsyncIOMotorDatabase) -> list[UserOption]:
    """Return active developers as id and name pairs for task assignment."""
    docs = await db["users"].find(
        {"role": UserRole.DEVELOPER.value, "is_active": True},
        {"name": 1},
    ).sort("name", ASCENDING).to_list(length=500)
    return [UserOption(id=str(doc["_id"]), name=doc["name"]) for doc in docs]


async def create_user(db: AsyncIOMotorDatabase, data: UserCreateRequest) -> UserResponse:
    """Create a user with an admin-specified role."""
    now = utc_now()
    user_doc = UserDocument(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
        is_active=data.is_active,
        created_at=now,
        updated_at=now,
    )
    payload = user_doc.model_dump(by_alias=True)
    try:
        await db["users"].insert_one(payload)
    except DuplicateKeyError:
        raise ConflictException("An account with this email already exists")
    return UserResponse.from_doc(payload)


async def get_user_by_id(db: AsyncIOMotorDatabase, user_id: str) -> UserResponse:
    """Fetch a single user by ID."""
    oid = parse_object_id(user_id, "user id")
    doc = await db["users"].find_one({"_id": oid})
    if doc is None:
        raise NotFoundException("User not found")
    return UserResponse.from_doc(doc)


async def update_user(
    db: AsyncIOMotorDatabase,
    user_id: str,
    data: UserUpdateRequest,
    acting_admin_id: str,
) -> UserResponse:
    """Update user profile fields, role, or activation state."""
    oid = parse_object_id(user_id, "user id")
    existing = await db["users"].find_one({"_id": oid})
    if existing is None:
        raise NotFoundException("User not found")

    if str(oid) == acting_admin_id and data.is_active is False:
        raise BadRequestException("You cannot deactivate your own account")

    updates = data.model_dump(exclude_unset=True)
    if not updates:
        return UserResponse.from_doc(existing)

    if "role" in updates and updates["role"] is not None:
        updates["role"] = updates["role"].value
    updates["updated_at"] = utc_now()

    try:
        await db["users"].update_one({"_id": oid}, {"$set": updates})
    except DuplicateKeyError:
        raise ConflictException("An account with this email already exists")

    updated = await db["users"].find_one({"_id": oid})
    return UserResponse.from_doc(updated)


async def delete_user(
    db: AsyncIOMotorDatabase, user_id: str, acting_admin_id: str
) -> None:
    """Delete a user and clear their developer references on projects and tasks."""
    oid = parse_object_id(user_id, "user id")
    if str(oid) == acting_admin_id:
        raise BadRequestException("You cannot delete your own account")

    result = await db["users"].delete_one({"_id": oid})
    if result.deleted_count == 0:
        raise NotFoundException("User not found")

    await db["projects"].update_many({"member_ids": oid}, {"$pull": {"member_ids": oid}})
    await db["tasks"].update_many({"assigned_to": oid}, {"$set": {"assigned_to": None}})
