from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.core.dependencies import require_roles
from app.models.enums import UserRole
from app.schemas.auth import UserResponse
from app.schemas.dashboard import (
    AdminDashboardResponse,
    DeveloperDashboardResponse,
    ManagerDashboardResponse,
)
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/admin",
    response_model=AdminDashboardResponse,
    summary="Get overall analytics for Admins",
)
async def admin_dashboard(
    _: UserResponse = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> AdminDashboardResponse:
    """Return platform-wide project and task analytics."""
    return await dashboard_service.get_admin_dashboard(db)


@router.get(
    "/manager",
    response_model=ManagerDashboardResponse,
    summary="Get analytics for Project Managers",
)
async def manager_dashboard(
    current_user: UserResponse = Depends(require_roles(UserRole.PROJECT_MANAGER)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> ManagerDashboardResponse:
    """Return analytics scoped to projects managed by the caller."""
    return await dashboard_service.get_manager_dashboard(db, current_user)


@router.get(
    "/developer",
    response_model=DeveloperDashboardResponse,
    summary="Get personal task analytics for Developers",
)
async def developer_dashboard(
    current_user: UserResponse = Depends(require_roles(UserRole.DEVELOPER)),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> DeveloperDashboardResponse:
    """Return personal task statistics and upcoming deadlines."""
    return await dashboard_service.get_developer_dashboard(db, current_user)
