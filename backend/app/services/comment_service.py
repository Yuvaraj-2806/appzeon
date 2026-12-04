from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING

from app.core.exceptions import ForbiddenException, NotFoundException
from app.models import CommentDocument, UserRole
from app.schemas.auth import UserResponse
from app.schemas.comment import CommentCreateRequest, CommentResponse
from app.schemas.common import PaginatedResponse
from app.services.task_service import get_task_with_access
from app.utils.object_id import parse_object_id, utc_now
from app.utils.pagination import fetch_users_meta, paginate_query


async def create_comment(
    db: AsyncIOMotorDatabase,
    task_id: str,
    data: CommentCreateRequest,
    current_user: UserResponse,
) -> CommentResponse:
    """Create a comment on a task accessible to the caller."""
    task = await get_task_with_access(db, task_id, current_user)
    now = utc_now()
    comment = CommentDocument(
        task_id=task["_id"],
        project_id=task["project_id"],
        author_id=ObjectId(current_user.id),
        content=data.content,
        created_at=now,
        updated_at=now,
    )
    payload = comment.model_dump(by_alias=True)
    await db["comments"].insert_one(payload)
    users_map = {current_user.id: (current_user.name, current_user.role)}
    return CommentResponse.from_doc(payload, users_map)


async def list_comments(
    db: AsyncIOMotorDatabase,
    task_id: str,
    current_user: UserResponse,
    page: int,
    page_size: int,
) -> PaginatedResponse[CommentResponse]:
    """Return paginated task comments ordered oldest first."""
    task = await get_task_with_access(db, task_id, current_user)
    docs, total = await paginate_query(
        db["comments"],
        {"task_id": task["_id"]},
        [("created_at", ASCENDING)],
        page,
        page_size,
    )
    users_map = await fetch_users_meta(db, [doc["author_id"] for doc in docs])
    items = [CommentResponse.from_doc(doc, users_map) for doc in docs]
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


async def delete_comment(
    db: AsyncIOMotorDatabase,
    task_id: str,
    comment_id: str,
    current_user: UserResponse,
) -> None:
    """Delete a comment if the caller is its author or an Admin."""
    task = await get_task_with_access(db, task_id, current_user)
    comment_oid = parse_object_id(comment_id, "comment id")
    comment = await db["comments"].find_one({"_id": comment_oid, "task_id": task["_id"]})
    if comment is None:
        raise NotFoundException("Comment not found")

    is_author = comment["author_id"] == ObjectId(current_user.id)
    if not is_author and current_user.role != UserRole.ADMIN:
        raise ForbiddenException("You can only delete your own comments")

    await db["comments"].delete_one({"_id": comment_oid})
