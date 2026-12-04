from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import TaskPriority, TaskStatus
from app.utils.dates import UtcDateTime, ensure_utc
from app.utils.object_id import utc_now


class TaskCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)
    project_id: str
    assigned_to: str | None = None
    priority: TaskPriority = TaskPriority.MEDIUM
    status: TaskStatus = TaskStatus.PENDING
    start_date: UtcDateTime
    due_date: UtcDateTime

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Task title must be at least 2 characters")
        return cleaned

    @model_validator(mode="after")
    def check_dates(self) -> "TaskCreateRequest":
        if self.due_date < self.start_date:
            raise ValueError("Task due date cannot be earlier than start date")
        return self


class TaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    project_id: str | None = None
    assigned_to: str | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    start_date: UtcDateTime | None = None
    due_date: UtcDateTime | None = None

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Task title must be at least 2 characters")
        return cleaned

    @model_validator(mode="after")
    def check_dates(self) -> "TaskUpdateRequest":
        if self.start_date and self.due_date and self.due_date < self.start_date:
            raise ValueError("Task due date cannot be earlier than start date")
        return self


class TaskStatusUpdateRequest(BaseModel):
    status: TaskStatus


class TaskResponse(BaseModel):
    id: str
    title: str
    description: str
    project_id: str
    project_name: str
    assigned_to: str | None
    assigned_to_name: str | None
    created_by: str
    priority: TaskPriority
    status: TaskStatus
    start_date: datetime
    due_date: datetime
    is_overdue: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_doc(
        cls,
        doc: dict,
        project_names: dict[str, str],
        user_names: dict[str, str],
        now: datetime | None = None,
    ) -> "TaskResponse":
        current_time = now or utc_now()
        task_status = TaskStatus(doc["status"])
        due_dt = ensure_utc(doc["due_date"])
        project_id = str(doc["project_id"])
        assigned_id = str(doc["assigned_to"]) if doc.get("assigned_to") else None

        return cls(
            id=str(doc["_id"]),
            title=doc["title"],
            description=doc.get("description", ""),
            project_id=project_id,
            project_name=project_names.get(project_id, ""),
            assigned_to=assigned_id,
            assigned_to_name=user_names.get(assigned_id) if assigned_id else None,
            created_by=str(doc["created_by"]),
            priority=TaskPriority(doc["priority"]),
            status=task_status,
            start_date=doc["start_date"],
            due_date=doc["due_date"],
            is_overdue=due_dt < current_time and task_status != TaskStatus.COMPLETED,
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )
