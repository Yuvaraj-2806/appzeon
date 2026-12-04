from datetime import date, datetime, time, timezone
from typing import Annotated, Any

from pydantic import BeforeValidator


def ensure_utc(value: datetime) -> datetime:
    """Attach UTC timezone if naive, or convert to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def parse_utc_datetime(value: Any) -> datetime:
    """Normalize ISO dates and datetimes into timezone-aware UTC datetimes."""
    if isinstance(value, datetime):
        return ensure_utc(value)
    if isinstance(value, date):
        return datetime.combine(value, time.min, tzinfo=timezone.utc)
    if isinstance(value, str):
        raw = value.strip()
        try:
            return ensure_utc(datetime.fromisoformat(raw.replace("Z", "+00:00")))
        except ValueError:
            parsed_d = date.fromisoformat(raw)
            return datetime.combine(parsed_d, time.min, tzinfo=timezone.utc)
    raise ValueError("Invalid date or datetime value")


UtcDateTime = Annotated[datetime, BeforeValidator(parse_utc_datetime)]
