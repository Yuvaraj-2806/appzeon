from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import ProjectStatus
from app.schemas.user import UserOption
from app.utils.dates import UtcDateTime


class ProjectCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    description: str = Field(default="", max_length=2000)
    status: ProjectStatus = ProjectStatus.PLANNING
    start_date: UtcDateTime
    end_date: UtcDateTime
    manager_id: str
    member_ids: list[str] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Project name must be at least 2 characters")
        return cleaned

    @model_validator(mode="after")
    def check_dates(self) -> "ProjectCreateRequest":
        if self.end_date < self.start_date:
            raise ValueError("Project end date cannot be earlier than start date")
        return self


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    status: ProjectStatus | None = None
    start_date: UtcDateTime | None = None
    end_date: UtcDateTime | None = None
    manager_id: str | None = None
    member_ids: list[str] | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Project name must be at least 2 characters")
        return cleaned

    @model_validator(mode="after")
    def check_dates(self) -> "ProjectUpdateRequest":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("Project end date cannot be earlier than start date")
        return self


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str
    status: ProjectStatus
    start_date: datetime
    end_date: datetime
    manager_id: str
    manager_name: str
    member_ids: list[str]
    members: list[UserOption]
    created_by: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_doc(cls, doc: dict, user_names: dict[str, str]) -> "ProjectResponse":
        manager_id = str(doc["manager_id"])
        member_ids = [str(mid) for mid in doc.get("member_ids", [])]
        return cls(
            id=str(doc["_id"]),
            name=doc["name"],
            description=doc.get("description", ""),
            status=ProjectStatus(doc["status"]),
            start_date=doc["start_date"],
            end_date=doc["end_date"],
            manager_id=manager_id,
            manager_name=user_names.get(manager_id, ""),
            member_ids=member_ids,
            members=[UserOption(id=mid, name=user_names.get(mid, "")) for mid in member_ids],
            created_by=str(doc["created_by"]),
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )
