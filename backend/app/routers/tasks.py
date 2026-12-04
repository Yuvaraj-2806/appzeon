from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.core.dependencies import get_current_user, require_roles
from app.models.enums import TaskPriority, TaskStatus, UserRole
from app.schemas.auth import UserResponse
from app.schemas.common import PaginatedResponse
from app.schemas.task import (
    TaskCreateRequest,
    TaskResponse,
    TaskStatusUpdateRequest,
    TaskUpdateRequest,
)
from app.services import task_service

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new task",
)
async def create_task(
    payload: TaskCreateRequest,
    current_user: UserResponse = Depends(
        require_roles(UserRole.ADMIN, UserRole.PROJECT_MANAGER)
    ),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> TaskResponse:
    """Create a task and optionally assign it to a project member."""
    return await task_service.create_task(db, payload, current_user)


@router.get(
    "",
    response_model=PaginatedResponse[TaskResponse],
    summary="List tasks visible to the current user",
)
async def list_tasks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    search: str | None = Query(default=None),
    status_filter: TaskStatus | None = Query(default=None, alias="status"),
    priority: TaskPriority | None = Query(default=None),
    project_id: str | None = Query(default=None),
    assigned_to: str | None = Query(default=None),
    overdue: bool | None = Query(default=None),
    sort_by: Literal["due_date", "created_at", "priority", "status"] = Query(
        default="due_date"
    ),
    sort_order: Literal["asc", "desc"] = Query(default="asc"),
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PaginatedResponse[TaskResponse]:
    """Return paginated tasks scoped by role and filtered by query parameters."""
    return await task_service.list_tasks(
        db,
        current_user,
        page,
        page_size,
        search,
        status_filter,
        priority,
        project_id,
        assigned_to,
        overdue,
        sort_by,
        sort_order,
    )


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Get task details by ID",
)
async def get_task(
    task_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> TaskResponse:
    """Return task details if the caller is permitted to view it."""
    return await task_service.get_task_by_id(db, task_id, current_user)


@router.put(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Update task fields or assignee",
)
async def update_task(
    task_id: str,
    payload: TaskUpdateRequest,
    current_user: UserResponse = Depends(
        require_roles(UserRole.ADMIN, UserRole.PROJECT_MANAGER)
    ),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> TaskResponse:
    """Update task properties or assignment as an Admin or Project Manager."""
    return await task_service.update_task(db, task_id, payload, current_user)


@router.patch(
    "/{task_id}/status",
    response_model=TaskResponse,
    summary="Update task workflow status",
)
async def update_task_status(
    task_id: str,
    payload: TaskStatusUpdateRequest,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> TaskResponse:
    """Change task status according to role workflow rules."""
    return await task_service.update_task_status(db, task_id, payload.status, current_user)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a task",
)
async def delete_task(
    task_id: str,
    current_user: UserResponse = Depends(
        require_roles(UserRole.ADMIN, UserRole.PROJECT_MANAGER)
    ),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete a task as an Admin or owning Project Manager."""
    await task_service.delete_task(db, task_id, current_user)
