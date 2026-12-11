import re
from datetime import date

from pydantic import BaseModel, ConfigDict, ValidationInfo, field_validator


class DateRangeDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_from: date | None = None
    date_to: date | None = None

    @field_validator("date_from", "date_to", mode="before")
    @classmethod
    def calendar_date(cls, value):
        if isinstance(value, str) and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError("Укажите дату в формате YYYY-MM-DD")
        return value

    @field_validator("date_to")
    @classmethod
    def in_order(cls, value, info: ValidationInfo):
        start = info.data.get("date_from")
        if value is not None and start is not None and value < start:
            raise ValueError("Конец периода предшествует началу")
        return value


class SummaryDTO(BaseModel):
    workout_count: int
