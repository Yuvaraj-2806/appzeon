from datetime import datetime

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import TaskPriority, TaskStatus
from app.utils.object_id import PyObjectId, utc_now


class TaskDocument(BaseModel):
    id: PyObjectId = Field(default_factory=ObjectId, alias="_id")
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)
    project_id: PyObjectId
    assigned_to: PyObjectId | None = None
    created_by: PyObjectId
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.PENDING
    start_date: datetime
    due_date: datetime
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Task title must be at least 2 characters")
        return cleaned

    @model_validator(mode="after")
    def validate_dates(self) -> "TaskDocument":
        if self.due_date < self.start_date:
            raise ValueError("Task due date cannot be earlier than start date")
        return self
