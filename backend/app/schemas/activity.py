from datetime import datetime
from typing import Any

from bson import ObjectId
from pydantic import BaseModel

from app.models.enums import ActivityAction, ActivityEntityType, UserRole


class ActivityLogResponse(BaseModel):
    id: str
    entity_type: ActivityEntityType
    entity_id: str
    project_id: str | None
    task_id: str | None
    actor_id: str
    actor_name: str
    actor_role: UserRole
    action: ActivityAction
    old_value: Any = None
    new_value: Any = None
    created_at: datetime

    @classmethod
    def from_doc(
        cls, doc: dict[str, Any], users_map: dict[str, tuple[str, UserRole]]
    ) -> "ActivityLogResponse":
        actor_id = str(doc["actor_id"])
        actor_name, actor_role = users_map.get(actor_id, ("Unknown", UserRole.DEVELOPER))

        old_val = doc.get("old_value")
        new_val = doc.get("new_value")
        details = doc.get("details") or {}
        if old_val is None and new_val is None and details:
            old_val = details.get("old_value", details.get("from"))
            new_val = details.get(
                "new_value",
                details.get("to")
                or details.get("title")
                or details.get("name")
                or details.get("assigned_to"),
            )

        if doc["action"] == ActivityAction.ASSIGNMENT_CHANGED.value:
            if isinstance(old_val, str) and ObjectId.is_valid(old_val) and old_val in users_map:
                old_val = users_map[old_val][0]
            if isinstance(new_val, str) and ObjectId.is_valid(new_val) and new_val in users_map:
                new_val = users_map[new_val][0]

        return cls(
            id=str(doc["_id"]),
            entity_type=ActivityEntityType(doc["entity_type"]),
            entity_id=str(doc["entity_id"]),
            project_id=str(doc["project_id"]) if doc.get("project_id") else None,
            task_id=str(doc["task_id"]) if doc.get("task_id") else None,
            actor_id=actor_id,
            actor_name=actor_name,
            actor_role=actor_role,
            action=ActivityAction(doc["action"]),
            old_value=old_val,
            new_value=new_val,
            created_at=doc["created_at"],
        )
