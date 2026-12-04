import re
from datetime import datetime
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.models import ActivityAction, ActivityEntityType, ProjectDocument, ProjectStatus, UserRole
from app.schemas.auth import UserResponse
from app.schemas.common import PaginatedResponse
from app.schemas.project import (
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.services.activity_service import record_activity
from app.utils.dates import ensure_utc
from app.utils.object_id import parse_object_id, utc_now
from app.utils.pagination import fetch_names_by_ids, paginate_query

ALLOWED_PROJECT_SORTS = {"created_at", "start_date", "end_date", "name", "status"}


async def _validate_manager(db: AsyncIOMotorDatabase, manager_id: str) -> ObjectId:
    oid = parse_object_id(manager_id, "manager_id")
    user = await db["users"].find_one({"_id": oid, "is_active": True}, {"role": 1})
    if user is None:
        raise BadRequestException("Selected project manager does not exist or is inactive")
    if user["role"] != UserRole.PROJECT_MANAGER.value:
        raise BadRequestException("manager_id must belong to a Project Manager")
    return oid


async def _validate_members(db: AsyncIOMotorDatabase, member_ids: list[str]) -> list[ObjectId]:
    oids = list(dict.fromkeys(parse_object_id(mid, "member_id") for mid in member_ids))
    if not oids:
        return []
    found = await db["users"].count_documents(
        {"_id": {"$in": oids}, "role": UserRole.DEVELOPER.value, "is_active": True}
    )
    if found != len(oids):
        raise BadRequestException("All project members must be active developers")
    return oids


async def _hydrate_projects(
    db: AsyncIOMotorDatabase, docs: list[dict[str, Any]]
) -> list[ProjectResponse]:
    user_ids: list[ObjectId] = []
    for doc in docs:
        user_ids.append(doc["manager_id"])
        user_ids.extend(doc.get("member_ids", []))
    user_names = await fetch_names_by_ids(db, "users", user_ids)
    return [ProjectResponse.from_doc(doc, user_names) for doc in docs]


def _can_view_project(doc: dict[str, Any], user: UserResponse) -> bool:
    user_oid = ObjectId(user.id)
    if user.role == UserRole.ADMIN:
        return True
    if user.role == UserRole.PROJECT_MANAGER:
        return doc["manager_id"] == user_oid
    return user_oid in doc.get("member_ids", [])


async def create_project(
    db: AsyncIOMotorDatabase, data: ProjectCreateRequest, current_user: UserResponse
) -> ProjectResponse:
    """Create a new project with a validated manager and developer team."""
    manager_oid = await _validate_manager(db, data.manager_id)
    member_oids = await _validate_members(db, data.member_ids)
    now = utc_now()

    project_doc = ProjectDocument(
        name=data.name,
        description=data.description,
        status=data.status,
        start_date=data.start_date,
        end_date=data.end_date,
        manager_id=manager_oid,
        member_ids=member_oids,
        created_by=ObjectId(current_user.id),
        created_at=now,
        updated_at=now,
    )
    payload = project_doc.model_dump(by_alias=True)
    await db["projects"].insert_one(payload)
    await record_activity(
        db,
        entity_type=ActivityEntityType.PROJECT,
        entity_id=payload["_id"],
        project_id=payload["_id"],
        actor_id=ObjectId(current_user.id),
        action=ActivityAction.PROJECT_CREATED,
        new_value=data.name,
    )
    items = await _hydrate_projects(db, [payload])
    return items[0]


async def list_projects(
    db: AsyncIOMotorDatabase,
    current_user: UserResponse,
    page: int,
    page_size: int,
    search: str | None = None,
    status_filter: ProjectStatus | None = None,
    manager_id: str | None = None,
    start_from: datetime | None = None,
    end_to: datetime | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> PaginatedResponse[ProjectResponse]:
    """Return paginated projects scoped to the caller's role."""
    query: dict[str, Any] = {}
    user_oid = ObjectId(current_user.id)

    if current_user.role == UserRole.PROJECT_MANAGER:
        query["manager_id"] = user_oid
    elif current_user.role == UserRole.DEVELOPER:
        query["member_ids"] = user_oid

    if search and search.strip():
        query["name"] = {"$regex": re.escape(search.strip()), "$options": "i"}
    if status_filter is not None:
        query["status"] = status_filter.value
    if manager_id is not None:
        mgr_oid = parse_object_id(manager_id, "manager_id")
        # Keep PM scope locked even if a different manager_id query param is supplied.
        if current_user.role == UserRole.PROJECT_MANAGER and mgr_oid != user_oid:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size)
        query["manager_id"] = mgr_oid
    if start_from is not None:
        query["start_date"] = {"$gte": start_from}
    if end_to is not None:
        query["end_date"] = {"$lte": end_to}

    sort_field = sort_by if sort_by in ALLOWED_PROJECT_SORTS else "created_at"
    direction = ASCENDING if sort_order == "asc" else DESCENDING

    docs, total = await paginate_query(
        db["projects"], query, [(sort_field, direction)], page, page_size
    )
    items = await _hydrate_projects(db, docs) if docs else []
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


async def get_project_by_id(
    db: AsyncIOMotorDatabase, project_id: str, current_user: UserResponse
) -> ProjectResponse:
    """Return a single project if the user has access to it."""
    oid = parse_object_id(project_id, "project id")
    doc = await db["projects"].find_one({"_id": oid})
    if doc is None or not _can_view_project(doc, current_user):
        raise NotFoundException("Project not found")
    items = await _hydrate_projects(db, [doc])
    return items[0]


async def update_project(
    db: AsyncIOMotorDatabase,
    project_id: str,
    data: ProjectUpdateRequest,
    current_user: UserResponse,
) -> ProjectResponse:
    """Update a project. Admins can edit all fields; PMs can edit their own projects except manager."""
    oid = parse_object_id(project_id, "project id")
    existing = await db["projects"].find_one({"_id": oid})
    if existing is None:
        raise NotFoundException("Project not found")

    if current_user.role == UserRole.PROJECT_MANAGER:
        if existing["manager_id"] != ObjectId(current_user.id):
            raise NotFoundException("Project not found")
        if data.manager_id is not None and data.manager_id != str(existing["manager_id"]):
            raise ForbiddenException("Only an Admin can reassign the project manager")

    updates = data.model_dump(exclude_unset=True)
    if not updates:
        items = await _hydrate_projects(db, [existing])
        return items[0]

    new_start = ensure_utc(updates.get("start_date", existing["start_date"]))
    new_end = ensure_utc(updates.get("end_date", existing["end_date"]))
    if new_end < new_start:
        raise BadRequestException("Project end date cannot be earlier than start date")

    if "manager_id" in updates:
        updates["manager_id"] = await _validate_manager(db, updates["manager_id"])
    if "member_ids" in updates:
        updates["member_ids"] = await _validate_members(db, updates["member_ids"])
    if "status" in updates and updates["status"] is not None:
        updates["status"] = updates["status"].value

    updates["updated_at"] = utc_now()
    await db["projects"].update_one({"_id": oid}, {"$set": updates})

    old_diff: dict[str, Any] = {}
    new_diff: dict[str, Any] = {}
    for field in ("name", "description", "status", "start_date", "end_date", "manager_id", "member_ids"):
        if field not in updates:
            continue
        old_val = existing.get(field)
        new_val = updates[field]
        if field in ("start_date", "end_date"):
            old_cmp = ensure_utc(old_val).isoformat()
            new_cmp = ensure_utc(new_val).isoformat()
        elif field == "manager_id":
            old_cmp = str(old_val)
            new_cmp = str(new_val)
        elif field == "member_ids":
            old_cmp = [str(x) for x in (old_val or [])]
            new_cmp = [str(x) for x in (new_val or [])]
        else:
            old_cmp = old_val
            new_cmp = new_val
        if old_cmp != new_cmp:
            old_diff[field] = old_cmp
            new_diff[field] = new_cmp

    if new_diff:
        await record_activity(
            db,
            entity_type=ActivityEntityType.PROJECT,
            entity_id=oid,
            project_id=oid,
            actor_id=ObjectId(current_user.id),
            action=ActivityAction.PROJECT_UPDATED,
            old_value=old_diff,
            new_value=new_diff,
        )

    updated = await db["projects"].find_one({"_id": oid})
    items = await _hydrate_projects(db, [updated])
    return items[0]


async def delete_project(
    db: AsyncIOMotorDatabase, project_id: str, current_user: UserResponse
) -> None:
    """Delete a project, its tasks, and record the deletion."""
    oid = parse_object_id(project_id, "project id")
    existing = await db["projects"].find_one({"_id": oid})
    if existing is None:
        raise NotFoundException("Project not found")
    await db["projects"].delete_one({"_id": oid})
    await db["tasks"].delete_many({"project_id": oid})
    await db["comments"].delete_many({"project_id": oid})
    await record_activity(
        db,
        entity_type=ActivityEntityType.PROJECT,
        entity_id=oid,
        project_id=oid,
        actor_id=ObjectId(current_user.id),
        action=ActivityAction.PROJECT_DELETED,
        old_value=existing["name"],
    )
