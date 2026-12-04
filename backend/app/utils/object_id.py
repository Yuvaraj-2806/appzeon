from datetime import datetime, timezone
from typing import Annotated, Any

from bson import ObjectId
from pydantic import BeforeValidator, PlainSerializer, WithJsonSchema

from app.core.exceptions import BadRequestException


def validate_object_id(value: Any) -> ObjectId:
    if isinstance(value, ObjectId):
        return value
    if isinstance(value, str) and ObjectId.is_valid(value):
        return ObjectId(value)
    raise ValueError("Invalid ObjectId")


def parse_object_id(value: str, label: str = "id") -> ObjectId:
    """Parse a string into ObjectId or raise BadRequestException."""
    if not ObjectId.is_valid(value):
        raise BadRequestException(f"Invalid {label}")
    return ObjectId(value)


PyObjectId = Annotated[
    ObjectId,
    BeforeValidator(validate_object_id),
    PlainSerializer(lambda v: str(v), return_type=str, when_used="json"),
    WithJsonSchema({"type": "string", "example": "65f1a2b3c4d5e6f7a8b9c0d1"}),
]


def utc_now() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)
