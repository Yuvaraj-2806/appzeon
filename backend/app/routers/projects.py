from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.core.dependencies import get_current_user, require_roles
from app.models.enums import ProjectStatus, UserRole
from app.schemas.auth import UserResponse
from app.schemas.common import PaginatedResponse
from app.schemas.project import (
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.services import project_service
from app.utils.dates import UtcDateTime

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new project",
)
async def create_project(
    payload: ProjectCreateRequest,
    current_user: UserResponse = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> ProjectResponse:
    """Create a project and assign a Project Manager as an Admin."""
    return await project_service.create_project(db, payload, current_user)


@router.get(
    "",
    response_model=PaginatedResponse[ProjectResponse],
    summary="List projects visible to the current user",
)
async def list_projects(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    search: str | None = Query(default=None),
    status_filter: ProjectStatus | None = Query(default=None, alias="status"),
    manager_id: str | None = Query(default=None),
    start_from: UtcDateTime | None = Query(default=None),
    end_to: UtcDateTime | None = Query(default=None),
    sort_by: Literal["created_at", "start_date", "end_date", "name", "status"] = Query(
        default="created_at"
    ),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PaginatedResponse[ProjectResponse]:
    """Return paginated projects filtered by role, search, status, manager, and dates."""
    return await project_service.list_projects(
        db,
        current_user,
        page,
        page_size,
        search,
        status_filter,
        manager_id,
        start_from,
        end_to,
        sort_by,
        sort_order,
    )


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Get project details by ID",
)
async def get_project(
    project_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> ProjectResponse:
    """Return project details if the caller is permitted to view it."""
    return await project_service.get_project_by_id(db, project_id, current_user)


@router.put(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Update a project",
)
async def update_project(
    project_id: str,
    payload: ProjectUpdateRequest,
    current_user: UserResponse = Depends(
        require_roles(UserRole.ADMIN, UserRole.PROJECT_MANAGER)
    ),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> ProjectResponse:
    """Update project details or team members within role boundaries."""
    return await project_service.update_project(db, project_id, payload, current_user)


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a project and its tasks",
)
async def delete_project(
    project_id: str,
    current_user: UserResponse = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete a project and cascade-delete all tasks inside it."""
    await project_service.delete_project(db, project_id, current_user)
