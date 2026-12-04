from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.enums import UserRole


class CommentCreateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=1000)

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Comment content cannot be empty")
        return cleaned


class CommentResponse(BaseModel):
    id: str
    task_id: str
    project_id: str
    author_id: str
    author_name: str
    author_role: UserRole
    content: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_doc(
        cls, doc: dict, users_map: dict[str, tuple[str, UserRole]]
    ) -> "CommentResponse":
        author_id = str(doc["author_id"])
        author_name, author_role = users_map.get(author_id, ("Unknown", UserRole.DEVELOPER))
        return cls(
            id=str(doc["_id"]),
            task_id=str(doc["task_id"]),
            project_id=str(doc["project_id"]),
            author_id=author_id,
            author_name=author_name,
            author_role=author_role,
            content=doc["content"],
            created_at=doc["created_at"],
            updated_at=doc["updated_at"],
        )
