from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING

from app.models import ActivityAction, ActivityEntityType, ActivityLogDocument
from app.schemas.activity import ActivityLogResponse
from app.schemas.auth import UserResponse
from app.schemas.common import PaginatedResponse
from app.utils.object_id import parse_object_id, utc_now
from app.utils.pagination import fetch_users_meta, paginate_query


async def record_activity(
    db: AsyncIOMotorDatabase,
    *,
    entity_type: ActivityEntityType,
    entity_id: ObjectId,
    actor_id: ObjectId,
    action: ActivityAction,
    project_id: ObjectId | None = None,
    task_id: ObjectId | None = None,
    old_value: Any = None,
    new_value: Any = None,
) -> None:
    """Persist an activity log entry inside MongoDB."""
    entry = ActivityLogDocument(
        entity_type=entity_type,
        entity_id=entity_id,
        project_id=project_id,
        task_id=task_id,
        actor_id=actor_id,
        action=action,
        old_value=old_value,
        new_value=new_value,
        created_at=utc_now(),
    )
    await db["activity_logs"].insert_one(entry.model_dump(by_alias=True))


async def _hydrate_activity_logs(
    db: AsyncIOMotorDatabase, docs: list[dict[str, Any]]
) -> list[ActivityLogResponse]:
    user_ids: list[ObjectId] = []
    for doc in docs:
        user_ids.append(doc["actor_id"])
        if doc.get("action") == ActivityAction.ASSIGNMENT_CHANGED.value:
            for field in ("old_value", "new_value"):
                val = doc.get(field)
                if isinstance(val, str) and ObjectId.is_valid(val):
                    user_ids.append(ObjectId(val))

    users_map = await fetch_users_meta(db, user_ids)
    return [ActivityLogResponse.from_doc(doc, users_map) for doc in docs]


async def list_task_activity(
    db: AsyncIOMotorDatabase,
    task_id: str,
    current_user: UserResponse,
    page: int,
    page_size: int,
) -> PaginatedResponse[ActivityLogResponse]:
    """Return paginated activity history for a task newest first."""
    from app.services.task_service import get_task_with_access

    task = await get_task_with_access(db, task_id, current_user)
    docs, total = await paginate_query(
        db["activity_logs"],
        {"task_id": task["_id"]},
        [("created_at", DESCENDING)],
        page,
        page_size,
    )
    items = await _hydrate_activity_logs(db, docs) if docs else []
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


async def list_all_activity(
    db: AsyncIOMotorDatabase,
    page: int,
    page_size: int,
    project_id: str | None = None,
) -> PaginatedResponse[ActivityLogResponse]:
    """Return overall paginated activity logs for Admins, optionally filtered by project."""
    query: dict[str, Any] = {}
    if project_id is not None:
        query["project_id"] = parse_object_id(project_id, "project_id")

    docs, total = await paginate_query(
        db["activity_logs"],
        query,
        [("created_at", DESCENDING)],
        page,
        page_size,
    )
    items = await _hydrate_activity_logs(db, docs) if docs else []
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)
