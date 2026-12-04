from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.errors import CollectionInvalid

from app.core.config import get_settings
from app.models.enums import (
    ActivityAction,
    ActivityEntityType,
    ProjectStatus,
    TaskPriority,
    TaskStatus,
    UserRole,
)

_client: AsyncIOMotorClient | None = None
_database: AsyncIOMotorDatabase | None = None


def _enum_values(enum_cls: type) -> list[str]:
    return [item.value for item in enum_cls]


COLLECTION_VALIDATORS: dict[str, dict[str, Any]] = {
    "users": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["name", "email", "password_hash", "role", "is_active", "created_at", "updated_at"],
            "properties": {
                "name": {"bsonType": "string", "minLength": 2, "maxLength": 100},
                "email": {"bsonType": "string", "minLength": 3},
                "password_hash": {"bsonType": "string", "minLength": 1},
                "role": {"enum": _enum_values(UserRole)},
                "is_active": {"bsonType": "bool"},
                "created_at": {"bsonType": "date"},
                "updated_at": {"bsonType": "date"},
            },
        }
    },
    "projects": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "name",
                "status",
                "start_date",
                "end_date",
                "manager_id",
                "member_ids",
                "created_by",
                "created_at",
                "updated_at",
            ],
            "properties": {
                "name": {"bsonType": "string", "minLength": 2, "maxLength": 150},
                "description": {"bsonType": "string"},
                "status": {"enum": _enum_values(ProjectStatus)},
                "start_date": {"bsonType": "date"},
                "end_date": {"bsonType": "date"},
                "manager_id": {"bsonType": "objectId"},
                "member_ids": {"bsonType": "array", "items": {"bsonType": "objectId"}},
                "created_by": {"bsonType": "objectId"},
                "created_at": {"bsonType": "date"},
                "updated_at": {"bsonType": "date"},
            },
        }
    },
    "tasks": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "title",
                "project_id",
                "created_by",
                "priority",
                "status",
                "start_date",
                "due_date",
                "created_at",
                "updated_at",
            ],
            "properties": {
                "title": {"bsonType": "string", "minLength": 2, "maxLength": 200},
                "description": {"bsonType": "string"},
                "project_id": {"bsonType": "objectId"},
                "assigned_to": {"bsonType": ["objectId", "null"]},
                "created_by": {"bsonType": "objectId"},
                "priority": {"enum": _enum_values(TaskPriority)},
                "status": {"enum": _enum_values(TaskStatus)},
                "start_date": {"bsonType": "date"},
                "due_date": {"bsonType": "date"},
                "created_at": {"bsonType": "date"},
                "updated_at": {"bsonType": "date"},
            },
        }
    },
    "comments": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["task_id", "project_id", "author_id", "content", "created_at", "updated_at"],
            "properties": {
                "task_id": {"bsonType": "objectId"},
                "project_id": {"bsonType": "objectId"},
                "author_id": {"bsonType": "objectId"},
                "content": {"bsonType": "string", "minLength": 1, "maxLength": 2000},
                "created_at": {"bsonType": "date"},
                "updated_at": {"bsonType": "date"},
            },
        }
    },
    "activity_logs": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["entity_type", "entity_id", "actor_id", "action", "created_at"],
            "properties": {
                "entity_type": {"enum": _enum_values(ActivityEntityType)},
                "entity_id": {"bsonType": "objectId"},
                "project_id": {"bsonType": ["objectId", "null"]},
                "task_id": {"bsonType": ["objectId", "null"]},
                "actor_id": {"bsonType": "objectId"},
                "action": {"enum": _enum_values(ActivityAction)},
                "details": {"bsonType": "object"},
                "created_at": {"bsonType": "date"},
            },
        }
    },
}


COLLECTION_INDEXES: dict[str, list[IndexModel]] = {
    "users": [
        IndexModel([("email", ASCENDING)], unique=True, name="idx_users_email_unique"),
        IndexModel([("role", ASCENDING)], name="idx_users_role"),
        IndexModel([("is_active", ASCENDING)], name="idx_users_is_active"),
    ],
    "projects": [
        IndexModel([("manager_id", ASCENDING)], name="idx_projects_manager_id"),
        IndexModel([("member_ids", ASCENDING)], name="idx_projects_member_ids"),
        IndexModel([("status", ASCENDING)], name="idx_projects_status"),
        IndexModel([("start_date", ASCENDING), ("end_date", ASCENDING)], name="idx_projects_dates"),
        IndexModel([("name", ASCENDING)], name="idx_projects_name"),
    ],
    "tasks": [
        IndexModel([("project_id", ASCENDING)], name="idx_tasks_project_id"),
        IndexModel([("assigned_to", ASCENDING)], name="idx_tasks_assigned_to"),
        IndexModel([("status", ASCENDING)], name="idx_tasks_status"),
        IndexModel([("priority", ASCENDING)], name="idx_tasks_priority"),
        IndexModel([("due_date", ASCENDING)], name="idx_tasks_due_date"),
        IndexModel([("assigned_to", ASCENDING), ("status", ASCENDING)], name="idx_tasks_assigned_status"),
        IndexModel([("project_id", ASCENDING), ("status", ASCENDING)], name="idx_tasks_project_status"),
    ],
    "comments": [
        IndexModel([("task_id", ASCENDING), ("created_at", ASCENDING)], name="idx_comments_task_created"),
        IndexModel([("author_id", ASCENDING)], name="idx_comments_author_id"),
    ],
    "activity_logs": [
        IndexModel([("task_id", ASCENDING), ("created_at", DESCENDING)], name="idx_activity_task_created"),
        IndexModel([("project_id", ASCENDING), ("created_at", DESCENDING)], name="idx_activity_project_created"),
        IndexModel([("created_at", DESCENDING)], name="idx_activity_created_at"),
        IndexModel([("actor_id", ASCENDING)], name="idx_activity_actor_id"),
    ],
}


async def connect_to_mongo() -> AsyncIOMotorDatabase:
    """Connect to MongoDB, verify connectivity, and initialize collections."""
    global _client, _database
    settings = get_settings()
    _client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
    _database = _client[settings.mongodb_db_name]
    await _client.admin.command("ping")
    await ensure_collections_and_indexes(_database)
    return _database


async def close_mongo_connection() -> None:
    """Close the shared MongoDB client connection."""
    global _client, _database
    if _client is not None:
        _client.close()
    _client = None
    _database = None


def get_database() -> AsyncIOMotorDatabase:
    """Return active MongoDB database instance."""
    if _database is None:
        raise RuntimeError("Database connection has not been initialized")
    return _database


async def ping_database() -> bool:
    """Check whether MongoDB responds to ping."""
    if _client is None:
        return False
    await _client.admin.command("ping")
    return True


async def ensure_collections_and_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create collections with schema validators and ensure indexes exist."""
    existing = set(await db.list_collection_names())

    for name, validator in COLLECTION_VALIDATORS.items():
        if name not in existing:
            try:
                await db.create_collection(name, validator=validator, validationLevel="strict")
            except CollectionInvalid:
                pass
        else:
            await db.command("collMod", name, validator=validator, validationLevel="strict")

        indexes = COLLECTION_INDEXES.get(name, [])
        if indexes:
            await db[name].create_indexes(indexes)
