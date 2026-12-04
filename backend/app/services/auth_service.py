from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    NotFoundException,
    UnauthorizedException,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.models import UserDocument, UserRole
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.utils.object_id import parse_object_id, utc_now


async def register_user(db: AsyncIOMotorDatabase, data: RegisterRequest) -> UserResponse:
    """Create a new developer account and return the public user representation."""
    now = utc_now()
    user_doc = UserDocument(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        # Public registration is always locked to Developer to prevent role escalation.
        role=UserRole.DEVELOPER,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    payload = user_doc.model_dump(by_alias=True)

    try:
        await db["users"].insert_one(payload)
    except DuplicateKeyError:
        raise ConflictException("An account with this email already exists")

    return UserResponse.from_doc(payload)


async def authenticate_user(db: AsyncIOMotorDatabase, data: LoginRequest) -> TokenResponse:
    """Validate user credentials and issue a signed JWT access token."""
    user_doc = await db["users"].find_one({"email": data.email})
    if user_doc is None or not verify_password(data.password, user_doc["password_hash"]):
        raise UnauthorizedException("Invalid email or password")

    if not user_doc.get("is_active", False):
        raise UnauthorizedException("User account is inactive")

    token = create_access_token(str(user_doc["_id"]), user_doc["role"])
    return TokenResponse(access_token=token, user=UserResponse.from_doc(user_doc))


async def change_user_password(
    db: AsyncIOMotorDatabase, user_id: str, data: ChangePasswordRequest
) -> None:
    """Verify the current password and store a newly hashed password."""
    oid = parse_object_id(user_id, "user id")
    user_doc = await db["users"].find_one({"_id": oid})
    if user_doc is None:
        raise NotFoundException("User not found")

    if not verify_password(data.current_password, user_doc["password_hash"]):
        raise UnauthorizedException("Current password is incorrect")

    if data.current_password == data.new_password:
        raise BadRequestException("New password must be different from current password")

    await db["users"].update_one(
        {"_id": oid},
        {"$set": {"password_hash": hash_password(data.new_password), "updated_at": utc_now()}},
    )


async def update_profile(
    db: AsyncIOMotorDatabase, user_id: str, data: ProfileUpdateRequest
) -> UserResponse:
    """Update the authenticated user's display name."""
    oid = parse_object_id(user_id, "user id")
    await db["users"].update_one(
        {"_id": oid},
        {"$set": {"name": data.name, "updated_at": utc_now()}},
    )
    updated = await db["users"].find_one({"_id": oid})
    if updated is None:
        raise NotFoundException("User not found")
    return UserResponse.from_doc(updated)
