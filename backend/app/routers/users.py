from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.schemas.auth import UserResponse
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserCreateRequest, UserOption, UserUpdateRequest
from app.services import user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "",
    response_model=PaginatedResponse[UserResponse],
    summary="List users with search, filters, and pagination",
)
async def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    search: str | None = Query(default=None),
    role: UserRole | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    _: UserResponse = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PaginatedResponse[UserResponse]:
    """Return a paginated list of users for Admins."""
    return await user_service.list_users(db, page, page_size, search, role, is_active)


@router.get(
    "/developers",
    response_model=list[UserOption],
    summary="List active developers for assignment dropdowns",
)
async def list_developers(
    _: UserResponse = Depends(require_roles(UserRole.ADMIN, UserRole.PROJECT_MANAGER)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> list[UserOption]:
    """Return minimal id and name records for active developers."""
    return await user_service.list_developer_options(db)


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user",
)
async def create_user(
    payload: UserCreateRequest,
    _: UserResponse = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> UserResponse:
    """Create a user account with any role as an Admin."""
    return await user_service.create_user(db, payload)


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get user details by ID",
)
async def get_user(
    user_id: str,
    _: UserResponse = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> UserResponse:
    """Return a single user record by ID."""
    return await user_service.get_user_by_id(db, user_id)


@router.put(
    "/{user_id}",
    response_model=UserResponse,
    summary="Update user profile, role, or status",
)
async def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    current_user: UserResponse = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> UserResponse:
    """Update user details, role, or activation state as an Admin."""
    return await user_service.update_user(db, user_id, payload, current_user.id)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a user account",
)
async def delete_user(
    user_id: str,
    current_user: UserResponse = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete a user account as an Admin."""
    await user_service.delete_user(db, user_id, current_user.id)
