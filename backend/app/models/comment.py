from datetime import datetime

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.object_id import PyObjectId, utc_now


class CommentDocument(BaseModel):
    id: PyObjectId = Field(default_factory=ObjectId, alias="_id")
    task_id: PyObjectId
    project_id: PyObjectId
    author_id: PyObjectId
    content: str = Field(..., min_length=1, max_length=2000)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Comment content cannot be empty")
        return cleaned
