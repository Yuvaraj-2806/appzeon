from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_database
from app.core.dependencies import get_current_user
from app.schemas.auth import UserResponse
from app.schemas.comment import CommentCreateRequest, CommentResponse
from app.schemas.common import PaginatedResponse
from app.services import comment_service

router = APIRouter(prefix="/tasks/{task_id}/comments", tags=["Comments"])


@router.post(
    "",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a comment to a task",
)
async def create_comment(
    task_id: str,
    payload: CommentCreateRequest,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> CommentResponse:
    """Create a comment on a task the user is allowed to access."""
    return await comment_service.create_comment(db, task_id, payload, current_user)


@router.get(
    "",
    response_model=PaginatedResponse[CommentResponse],
    summary="List task comments oldest first",
)
async def list_comments(
    task_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> PaginatedResponse[CommentResponse]:
    """Return paginated comments for a task."""
    return await comment_service.list_comments(db, task_id, current_user, page, page_size)


@router.delete(
    "/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a comment",
)
async def delete_comment(
    task_id: str,
    comment_id: str,
    current_user: UserResponse = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> None:
    """Delete a comment as its author or an Admin."""
    await comment_service.delete_comment(db, task_id, comment_id, current_user)
