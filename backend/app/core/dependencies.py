from bson import ObjectId
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.security import decode_access_token
from app.models.enums import UserRole
from app.schemas.auth import UserResponse

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> UserResponse:
    """Resolve and verify the authenticated active user from the Bearer JWT."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise UnauthorizedException("Authentication credentials were not provided")

    payload = decode_access_token(credentials.credentials)
    sub = payload.get("sub")
    if not isinstance(sub, str) or not ObjectId.is_valid(sub):
        raise UnauthorizedException("Invalid user identifier in token")

    user_doc = await db["users"].find_one({"_id": ObjectId(sub)})
    if user_doc is None:
        raise UnauthorizedException("User account no longer exists")
    if not user_doc.get("is_active", False):
        raise UnauthorizedException("User account is inactive")

    return UserResponse.from_doc(user_doc)


def require_roles(*allowed_roles: UserRole):
    """Return a dependency that restricts access to the given user roles."""

    async def role_guard(current_user: UserResponse = Depends(get_current_user)) -> UserResponse:
        if current_user.role not in allowed_roles:
            raise ForbiddenException("You do not have permission to perform this action")
        return current_user

    return role_guard
