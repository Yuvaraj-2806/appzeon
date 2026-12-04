import re
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.models import (
    ActivityAction,
    ActivityEntityType,
    TaskDocument,
    TaskPriority,
    TaskStatus,
    UserRole,
)
from app.schemas.auth import UserResponse
from app.schemas.common import PaginatedResponse
from app.schemas.task import TaskCreateRequest, TaskResponse, TaskUpdateRequest
from app.services.activity_service import record_activity
from app.utils.dates import ensure_utc
from app.utils.object_id import parse_object_id, utc_now
from app.utils.pagination import fetch_names_by_ids, paginate_query

ALLOWED_TASK_SORTS = {"due_date", "created_at", "priority", "status"}


async def _get_accessible_project_for_write(
    db: AsyncIOMotorDatabase, project_id_str: str, current_user: UserResponse
) -> dict[str, Any]:
    project_oid = parse_object_id(project_id_str, "project_id")
    project = await db["projects"].find_one({"_id": project_oid})
    if project is None:
        raise NotFoundException("Project not found")
    if current_user.role == UserRole.PROJECT_MANAGER and project["manager_id"] != ObjectId(current_user.id):
        raise NotFoundException("Project not found")
    return project


async def _validate_assignee(
    db: AsyncIOMotorDatabase, project: dict[str, Any], assigned_to: str | None
) -> ObjectId | None:
    if assigned_to is None:
        return None
    assignee_oid = parse_object_id(assigned_to, "assigned_to")
    if assignee_oid not in project.get("member_ids", []):
        raise BadRequestException("Assignee must be a member of the project")

    user = await db["users"].find_one(
        {"_id": assignee_oid, "role": UserRole.DEVELOPER.value, "is_active": True},
        {"_id": 1},
    )
    if user is None:
        raise BadRequestException("Assignee must be an active developer")
    return assignee_oid


async def get_task_with_access(
    db: AsyncIOMotorDatabase, task_id: str, current_user: UserResponse
) -> dict[str, Any]:
    task_oid = parse_object_id(task_id, "task id")
    task = await db["tasks"].find_one({"_id": task_oid})
    if task is None:
        raise NotFoundException("Task not found")

    if current_user.role == UserRole.ADMIN:
        return task

    user_oid = ObjectId(current_user.id)
    if current_user.role == UserRole.DEVELOPER:
        if task.get("assigned_to") != user_oid:
            raise NotFoundException("Task not found")
        return task

    project = await db["projects"].find_one({"_id": task["project_id"]}, {"manager_id": 1})
    if project is None or project["manager_id"] != user_oid:
        raise NotFoundException("Task not found")
    return task


async def _hydrate_tasks(
    db: AsyncIOMotorDatabase, docs: list[dict[str, Any]]
) -> list[TaskResponse]:
    project_ids = [doc["project_id"] for doc in docs]
    user_ids = [doc["assigned_to"] for doc in docs if doc.get("assigned_to")]
    project_names = await fetch_names_by_ids(db, "projects", project_ids)
    user_names = await fetch_names_by_ids(db, "users", user_ids)
    now = utc_now()
    return [TaskResponse.from_doc(doc, project_names, user_names, now) for doc in docs]


async def create_task(
    db: AsyncIOMotorDatabase, data: TaskCreateRequest, current_user: UserResponse
) -> TaskResponse:
    """Create a task inside a project managed by the caller (or any project for Admin)."""
    project = await _get_accessible_project_for_write(db, data.project_id, current_user)
    assignee_oid = await _validate_assignee(db, project, data.assigned_to)
    now = utc_now()

    task_doc = TaskDocument(
        title=data.title,
        description=data.description,
        project_id=project["_id"],
        assigned_to=assignee_oid,
        created_by=ObjectId(current_user.id),
        priority=data.priority,
        status=data.status,
        start_date=data.start_date,
        due_date=data.due_date,
        created_at=now,
        updated_at=now,
    )
    payload = task_doc.model_dump(by_alias=True)
    await db["tasks"].insert_one(payload)
    await record_activity(
        db,
        entity_type=ActivityEntityType.TASK,
        entity_id=payload["_id"],
        project_id=project["_id"],
        task_id=payload["_id"],
        actor_id=ObjectId(current_user.id),
        action=ActivityAction.TASK_CREATED,
        new_value=data.title,
    )
    items = await _hydrate_tasks(db, [payload])
    return items[0]


async def list_tasks(
    db: AsyncIOMotorDatabase,
    current_user: UserResponse,
    page: int,
    page_size: int,
    search: str | None = None,
    status_filter: TaskStatus | None = None,
    priority_filter: TaskPriority | None = None,
    project_id: str | None = None,
    assigned_to: str | None = None,
    overdue: bool | None = None,
    sort_by: str = "due_date",
    sort_order: str = "asc",
) -> PaginatedResponse[TaskResponse]:
    """Return paginated tasks scoped by role and filtered by search, status, priority, and due state."""
    query: dict[str, Any] = {}
    user_oid = ObjectId(current_user.id)

    if current_user.role == UserRole.DEVELOPER:
        query["assigned_to"] = user_oid
    elif current_user.role == UserRole.PROJECT_MANAGER:
        managed = await db["projects"].find({"manager_id": user_oid}, {"_id": 1}).to_list(length=500)
        managed_ids = [p["_id"] for p in managed]
        if not managed_ids:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size)
        query["project_id"] = {"$in": managed_ids}

    if project_id is not None:
        proj_oid = parse_object_id(project_id, "project_id")
        if current_user.role == UserRole.PROJECT_MANAGER and proj_oid not in query["project_id"]["$in"]:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size)
        query["project_id"] = proj_oid

    if assigned_to is not None:
        assignee_oid = parse_object_id(assigned_to, "assigned_to")
        if current_user.role == UserRole.DEVELOPER and assignee_oid != user_oid:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size)
        query["assigned_to"] = assignee_oid

    if search and search.strip():
        query["title"] = {"$regex": re.escape(search.strip()), "$options": "i"}
    if status_filter is not None:
        query["status"] = status_filter.value
    if priority_filter is not None:
        query["priority"] = priority_filter.value

    if overdue is True:
        now = utc_now()
        query["due_date"] = {"$lt": now}
        if status_filter == TaskStatus.COMPLETED:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size)
        query["status"] = status_filter.value if status_filter else {"$ne": TaskStatus.COMPLETED.value}
    elif overdue is False:
        now = utc_now()
        query["$or"] = [
            {"status": TaskStatus.COMPLETED.value},
            {"due_date": {"$gte": now}},
        ]

    sort_field = sort_by if sort_by in ALLOWED_TASK_SORTS else "due_date"
    direction = ASCENDING if sort_order == "asc" else DESCENDING

    docs, total = await paginate_query(
        db["tasks"], query, [(sort_field, direction)], page, page_size
    )
    items = await _hydrate_tasks(db, docs) if docs else []
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


async def get_task_by_id(
    db: AsyncIOMotorDatabase, task_id: str, current_user: UserResponse
) -> TaskResponse:
    """Return a single task if the caller is allowed to view it."""
    task = await get_task_with_access(db, task_id, current_user)
    items = await _hydrate_tasks(db, [task])
    return items[0]


async def update_task(
    db: AsyncIOMotorDatabase,
    task_id: str,
    data: TaskUpdateRequest,
    current_user: UserResponse,
) -> TaskResponse:
    """Update task fields and assignment as an Admin or owning Project Manager."""
    existing = await get_task_with_access(db, task_id, current_user)
    updates = data.model_dump(exclude_unset=True)
    if not updates:
        items = await _hydrate_tasks(db, [existing])
        return items[0]

    target_project_id = updates.get("project_id", str(existing["project_id"]))
    project = await _get_accessible_project_for_write(db, target_project_id, current_user)

    if "project_id" in updates:
        updates["project_id"] = project["_id"]

    if "assigned_to" in updates:
        updates["assigned_to"] = await _validate_assignee(db, project, updates["assigned_to"])
    elif "project_id" in updates and existing.get("assigned_to") is not None:
        # Re-validate existing assignee if the task is moved to another project.
        await _validate_assignee(db, project, str(existing["assigned_to"]))

    new_start = ensure_utc(updates.get("start_date", existing["start_date"]))
    new_due = ensure_utc(updates.get("due_date", existing["due_date"]))
    if new_due < new_start:
        raise BadRequestException("Task due date cannot be earlier than start date")

    if "priority" in updates and updates["priority"] is not None:
        updates["priority"] = updates["priority"].value
    if "status" in updates and updates["status"] is not None:
        updates["status"] = updates["status"].value

    updates["updated_at"] = utc_now()
    await db["tasks"].update_one({"_id": existing["_id"]}, {"$set": updates})

    actor_oid = ObjectId(current_user.id)
    target_project_oid = updates.get("project_id", existing["project_id"])

    if "status" in updates and updates["status"] != existing["status"]:
        await record_activity(
            db,
            entity_type=ActivityEntityType.TASK,
            entity_id=existing["_id"],
            project_id=target_project_oid,
            task_id=existing["_id"],
            actor_id=actor_oid,
            action=ActivityAction.STATUS_CHANGED,
            old_value=existing["status"],
            new_value=updates["status"],
        )

    if "assigned_to" in updates and updates["assigned_to"] != existing.get("assigned_to"):
        old_assignee = str(existing["assigned_to"]) if existing.get("assigned_to") else None
        new_assignee = str(updates["assigned_to"]) if updates["assigned_to"] else None
        await record_activity(
            db,
            entity_type=ActivityEntityType.TASK,
            entity_id=existing["_id"],
            project_id=target_project_oid,
            task_id=existing["_id"],
            actor_id=actor_oid,
            action=ActivityAction.ASSIGNMENT_CHANGED,
            old_value=old_assignee,
            new_value=new_assignee,
        )

    old_diff: dict[str, Any] = {}
    new_diff: dict[str, Any] = {}
    for field in ("title", "description", "priority", "start_date", "due_date", "project_id"):
        if field not in updates:
            continue
        old_val = existing.get(field)
        new_val = updates[field]
        if field in ("start_date", "due_date"):
            old_cmp = ensure_utc(old_val).isoformat()
            new_cmp = ensure_utc(new_val).isoformat()
        elif field == "project_id":
            old_cmp = str(old_val)
            new_cmp = str(new_val)
        else:
            old_cmp = old_val
            new_cmp = new_val
        if old_cmp != new_cmp:
            old_diff[field] = old_cmp
            new_diff[field] = new_cmp

    if new_diff:
        await record_activity(
            db,
            entity_type=ActivityEntityType.TASK,
            entity_id=existing["_id"],
            project_id=target_project_oid,
            task_id=existing["_id"],
            actor_id=actor_oid,
            action=ActivityAction.TASK_UPDATED,
            old_value=old_diff,
            new_value=new_diff,
        )

    updated = await db["tasks"].find_one({"_id": existing["_id"]})
    items = await _hydrate_tasks(db, [updated])
    return items[0]


async def update_task_status(
    db: AsyncIOMotorDatabase,
    task_id: str,
    new_status: TaskStatus,
    current_user: UserResponse,
) -> TaskResponse:
    """Update task status while enforcing developer transition restrictions."""
    existing = await get_task_with_access(db, task_id, current_user)
    current_status = TaskStatus(existing["status"])

    if current_user.role == UserRole.DEVELOPER:
        if new_status not in (TaskStatus.IN_PROGRESS, TaskStatus.IN_REVIEW):
            raise ForbiddenException(
                "Developers can only move tasks to In Progress or In Review"
            )
        if current_status in (TaskStatus.IN_REVIEW, TaskStatus.COMPLETED):
            raise ForbiddenException(
                "Only a Project Manager or Admin can move a task back from In Review or Completed"
            )

    await db["tasks"].update_one(
        {"_id": existing["_id"]},
        {"$set": {"status": new_status.value, "updated_at": utc_now()}},
    )
    if new_status != current_status:
        await record_activity(
            db,
            entity_type=ActivityEntityType.TASK,
            entity_id=existing["_id"],
            project_id=existing["project_id"],
            task_id=existing["_id"],
            actor_id=ObjectId(current_user.id),
            action=ActivityAction.STATUS_CHANGED,
            old_value=current_status.value,
            new_value=new_status.value,
        )
    updated = await db["tasks"].find_one({"_id": existing["_id"]})
    items = await _hydrate_tasks(db, [updated])
    return items[0]


async def delete_task(
    db: AsyncIOMotorDatabase, task_id: str, current_user: UserResponse
) -> None:
    """Delete a task, its comments, and record the deletion."""
    existing = await get_task_with_access(db, task_id, current_user)
    await db["tasks"].delete_one({"_id": existing["_id"]})
    await db["comments"].delete_many({"task_id": existing["_id"]})
    await record_activity(
        db,
        entity_type=ActivityEntityType.TASK,
        entity_id=existing["_id"],
        project_id=existing["project_id"],
        task_id=existing["_id"],
        actor_id=ObjectId(current_user.id),
        action=ActivityAction.TASK_DELETED,
        old_value=existing["title"],
    )
