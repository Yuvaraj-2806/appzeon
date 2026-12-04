from datetime import datetime
from typing import Any

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ActivityAction, ActivityEntityType
from app.utils.object_id import PyObjectId, utc_now


class ActivityLogDocument(BaseModel):
    id: PyObjectId = Field(default_factory=ObjectId, alias="_id")
    entity_type: ActivityEntityType
    entity_id: PyObjectId
    project_id: PyObjectId | None = None
    task_id: PyObjectId | None = None
    actor_id: PyObjectId
    action: ActivityAction
    old_value: Any = None
    new_value: Any = None
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)
