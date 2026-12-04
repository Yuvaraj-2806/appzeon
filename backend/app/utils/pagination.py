from typing import Any

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorCollection, AsyncIOMotorDatabase

from app.models.enums import UserRole


async def paginate_query(
    collection: AsyncIOMotorCollection,
    filter_query: dict[str, Any],
    sort: list[tuple[str, int]],
    page: int,
    page_size: int,
) -> tuple[list[dict[str, Any]], int]:
    """Run a count and paginated find query on a MongoDB collection."""
    total = await collection.count_documents(filter_query)
    if total == 0:
        return [], 0

    skip = (page - 1) * page_size
    cursor = collection.find(filter_query).sort(sort).skip(skip).limit(page_size)
    items = await cursor.to_list(length=page_size)
    return items, total


async def fetch_names_by_ids(
    db: AsyncIOMotorDatabase,
    collection_name: str,
    ids: list[ObjectId],
    field: str = "name",
) -> dict[str, str]:
    """Fetch a mapping of string ObjectId -> field value in a single $in query."""
    unique_ids = list(dict.fromkeys(ids))
    if not unique_ids:
        return {}

    docs = await db[collection_name].find(
        {"_id": {"$in": unique_ids}},
        {field: 1},
    ).to_list(length=len(unique_ids))
    return {str(doc["_id"]): doc.get(field, "") for doc in docs}


async def fetch_users_meta(
    db: AsyncIOMotorDatabase, ids: list[ObjectId]
) -> dict[str, tuple[str, UserRole]]:
    """Fetch a mapping of string ObjectId -> (name, role) in a single $in query."""
    unique_ids = list(dict.fromkeys(ids))
    if not unique_ids:
        return {}

    docs = await db["users"].find(
        {"_id": {"$in": unique_ids}},
        {"name": 1, "role": 1},
    ).to_list(length=len(unique_ids))
    return {
        str(doc["_id"]): (doc.get("name", ""), UserRole(doc["role"]))
        for doc in docs
    }
