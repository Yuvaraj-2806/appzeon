from datetime import date, datetime, time, timezone
from typing import Annotated, Any

from pydantic import BeforeValidator


def parse_utc_datetime(value: Any) -> datetime:
    """Normalize ISO dates and datetimes into timezone-aware UTC datetimes."""
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    if isinstance(value, date):
        return datetime.combine(value, time.min, tzinfo=timezone.utc)
    if isinstance(value, str):
        raw = value.strip()
        try:
            parsed_dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return (
                parsed_dt.replace(tzinfo=timezone.utc)
                if parsed_dt.tzinfo is None
                else parsed_dt.astimezone(timezone.utc)
            )
        except ValueError:
            parsed_d = date.fromisoformat(raw)
            return datetime.combine(parsed_d, time.min, tzinfo=timezone.utc)
    raise ValueError("Invalid date or datetime value")


UtcDateTime = Annotated[datetime, BeforeValidator(parse_utc_datetime)]
