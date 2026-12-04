from datetime import datetime
from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.enums import TaskPriority, TaskStatus
from app.schemas.auth import UserResponse
from app.schemas.dashboard import (
    AdminDashboardResponse,
    ChartCountItem,
    DeveloperDashboardResponse,
    DeveloperWorkloadItem,
    ManagerDashboardResponse,
    ProjectWorkloadItem,
    UpcomingDeadlineItem,
)
from app.utils.dates import ensure_utc
from app.utils.object_id import utc_now


async def _run_task_facet(
    db: AsyncIOMotorDatabase,
    task_match: dict[str, Any],
    now: datetime,
    *,
    include_developers: bool = False,
    include_projects: bool = False,
    include_deadlines: bool = False,
) -> dict[str, Any]:
    """Run a single $facet aggregation on tasks for counts and chart data."""
    facets: dict[str, list[dict[str, Any]]] = {
        "summary": [
            {
                "$group": {
                    "_id": None,
                    "total_tasks": {"$sum": 1},
                    "pending": {"$sum": {"$cond": [{"$eq": ["$status", TaskStatus.PENDING.value]}, 1, 0]}},
                    "in_progress": {
                        "$sum": {"$cond": [{"$eq": ["$status", TaskStatus.IN_PROGRESS.value]}, 1, 0]}
                    },
                    "in_review": {
                        "$sum": {"$cond": [{"$eq": ["$status", TaskStatus.IN_REVIEW.value]}, 1, 0]}
                    },
                    "completed": {
                        "$sum": {"$cond": [{"$eq": ["$status", TaskStatus.COMPLETED.value]}, 1, 0]}
                    },
                    "overdue": {
                        "$sum": {
                            "$cond": [
                                {
                                    "$and": [
                                        {"$ne": ["$status", TaskStatus.COMPLETED.value]},
                                        {"$lt": ["$due_date", now]},
                                    ]
                                },
                                1,
                                0,
                            ]
                        }
                    },
                }
            }
        ],
        "by_status": [{"$group": {"_id": "$status", "count": {"$sum": 1}}}],
        "by_priority": [{"$group": {"_id": "$priority", "count": {"$sum": 1}}}],
    }

    if include_developers:
        facets["per_developer"] = [
            {"$match": {"assigned_to": {"$ne": None}}},
            {"$group": {"_id": "$assigned_to", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {
                "$lookup": {
                    "from": "users",
                    "localField": "_id",
                    "foreignField": "_id",
                    "as": "user",
                }
            },
            {"$unwind": {"path": "$user", "preserveNullAndEmptyArrays": True}},
            {"$project": {"count": 1, "name": {"$ifNull": ["$user.name", "Unknown"]}}},
        ]

    if include_projects:
        facets["per_project"] = [
            {"$group": {"_id": "$project_id", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {
                "$lookup": {
                    "from": "projects",
                    "localField": "_id",
                    "foreignField": "_id",
                    "as": "project",
                }
            },
            {"$unwind": {"path": "$project", "preserveNullAndEmptyArrays": True}},
            {"$project": {"count": 1, "name": {"$ifNull": ["$project.name", "Unknown"]}}},
        ]

    if include_deadlines:
        facets["upcoming_deadlines"] = [
            {"$match": {"status": {"$ne": TaskStatus.COMPLETED.value}}},
            {"$sort": {"due_date": 1}},
            {"$limit": 5},
            {
                "$lookup": {
                    "from": "projects",
                    "localField": "project_id",
                    "foreignField": "_id",
                    "as": "project",
                }
            },
            {"$unwind": {"path": "$project", "preserveNullAndEmptyArrays": True}},
            {
                "$project": {
                    "title": 1,
                    "project_id": 1,
                    "priority": 1,
                    "status": 1,
                    "due_date": 1,
                    "project_name": {"$ifNull": ["$project.name", "Unknown"]},
                }
            },
        ]

    results = await db["tasks"].aggregate(
        [{"$match": task_match}, {"$facet": facets}]
    ).to_list(length=1)
    return results[0] if results else {}


def _build_base_metrics(total_projects: int, facet_data: dict[str, Any]) -> dict[str, Any]:
    summary_list = facet_data.get("summary") or []
    summary = summary_list[0] if summary_list else {}

    total_tasks = summary.get("total_tasks", 0)
    completed = summary.get("completed", 0)
    completion_pct = round((completed / total_tasks) * 100, 1) if total_tasks > 0 else 0.0

    status_counts = {row["_id"]: row["count"] for row in facet_data.get("by_status", [])}
    priority_counts = {row["_id"]: row["count"] for row in facet_data.get("by_priority", [])}

    return {
        "total_projects": total_projects,
        "total_tasks": total_tasks,
        "pending": summary.get("pending", 0),
        "in_progress": summary.get("in_progress", 0),
        "in_review": summary.get("in_review", 0),
        "completed": completed,
        "overdue": summary.get("overdue", 0),
        "completion_percentage": completion_pct,
        "tasks_by_status": [
            ChartCountItem(name=s.value, count=status_counts.get(s.value, 0))
            for s in TaskStatus
        ],
        "tasks_by_priority": [
            ChartCountItem(name=p.value, count=priority_counts.get(p.value, 0))
            for p in TaskPriority
        ],
    }


async def get_admin_dashboard(db: AsyncIOMotorDatabase) -> AdminDashboardResponse:
    """Aggregate platform-wide project and task metrics for Admins."""
    now = utc_now()
    total_projects = await db["projects"].count_documents({})
    facet_data = await _run_task_facet(
        db, {}, now, include_developers=True, include_projects=True
    )
    base = _build_base_metrics(total_projects, facet_data)
    return AdminDashboardResponse(
        **base,
        tasks_per_developer=[
            DeveloperWorkloadItem(
                developer_id=str(row["_id"]), name=row["name"], count=row["count"]
            )
            for row in facet_data.get("per_developer", [])
        ],
        tasks_per_project=[
            ProjectWorkloadItem(
                project_id=str(row["_id"]), name=row["name"], count=row["count"]
            )
            for row in facet_data.get("per_project", [])
        ],
    )


async def get_manager_dashboard(
    db: AsyncIOMotorDatabase, current_user: UserResponse
) -> ManagerDashboardResponse:
    """Aggregate project and task metrics scoped to a Project Manager's projects."""
    now = utc_now()
    user_oid = ObjectId(current_user.id)
    managed = await db["projects"].find({"manager_id": user_oid}, {"_id": 1}).to_list(length=500)
    managed_ids = [p["_id"] for p in managed]

    facet_data = await _run_task_facet(
        db, {"project_id": {"$in": managed_ids}}, now, include_developers=True
    )
    base = _build_base_metrics(len(managed_ids), facet_data)
    return ManagerDashboardResponse(
        **base,
        tasks_per_developer=[
            DeveloperWorkloadItem(
                developer_id=str(row["_id"]), name=row["name"], count=row["count"]
            )
            for row in facet_data.get("per_developer", [])
        ],
    )


async def get_developer_dashboard(
    db: AsyncIOMotorDatabase, current_user: UserResponse
) -> DeveloperDashboardResponse:
    """Aggregate personal task metrics and upcoming deadlines for a Developer."""
    now = utc_now()
    user_oid = ObjectId(current_user.id)
    total_projects = await db["projects"].count_documents({"member_ids": user_oid})
    facet_data = await _run_task_facet(
        db, {"assigned_to": user_oid}, now, include_deadlines=True
    )
    base = _build_base_metrics(total_projects, facet_data)
    deadlines = [
        UpcomingDeadlineItem(
            id=str(row["_id"]),
            title=row["title"],
            project_id=str(row["project_id"]),
            project_name=row["project_name"],
            priority=TaskPriority(row["priority"]),
            status=TaskStatus(row["status"]),
            due_date=row["due_date"],
            is_overdue=ensure_utc(row["due_date"]) < now,
        )
        for row in facet_data.get("upcoming_deadlines", [])
    ]
    return DeveloperDashboardResponse(**base, upcoming_deadlines=deadlines)
