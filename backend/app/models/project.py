from datetime import datetime

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import ProjectStatus
from app.utils.object_id import PyObjectId, utc_now


class ProjectDocument(BaseModel):
    id: PyObjectId = Field(default_factory=ObjectId, alias="_id")
    name: str = Field(..., min_length=2, max_length=150)
    description: str = Field(default="", max_length=2000)
    status: ProjectStatus = ProjectStatus.PLANNING
    start_date: datetime
    end_date: datetime
    manager_id: PyObjectId
    member_ids: list[PyObjectId] = Field(default_factory=list)
    created_by: PyObjectId
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Project name must be at least 2 characters")
        return cleaned

    @model_validator(mode="after")
    def validate_project_fields(self) -> "ProjectDocument":
        if self.end_date < self.start_date:
            raise ValueError("Project end date cannot be earlier than start date")
        # Preserve order while deduplicating developer references.
        self.member_ids = list(dict.fromkeys(self.member_ids))
        return self
