from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.core.dependencies import get_current_user, require_roles
from app.models.enums import UserRole
from app.schemas.activity import ActivityLogResponse
from app.schemas.auth import UserResponse
from app.schemas.common import PaginatedResponse
from app.services import activity_service

router = APIRouter(tags=["Activity"])


@router.get(
    "/tasks/{task_id}/activity",
    response_model=PaginatedResponse[ActivityLogResponse],
    summary="List activity history for a task newest first",
)
async def list_task_activity(
    task_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PaginatedResponse[ActivityLogResponse]:
    """Return paginated activity log entries for a task."""
    return await activity_service.list_task_activity(db, task_id, current_user, page, page_size)


@router.get(
    "/activity",
    response_model=PaginatedResponse[ActivityLogResponse],
    summary="List overall activity history for Admins",
)
async def list_all_activity(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    project_id: str | None = Query(default=None),
    _: UserResponse = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PaginatedResponse[ActivityLogResponse]:
    """Return paginated platform activity logs optionally filtered by project."""
    return await activity_service.list_all_activity(db, page, page_size, project_id)
