from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationInfo, field_serializer, field_validator

from app.schemas.common import CalendarDate


class DateRangeDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date_from: CalendarDate | None = None
    date_to: CalendarDate | None = None

    @field_validator("date_to")
    @classmethod
    def in_order(cls, value, info: ValidationInfo):
        start = info.data.get("date_from")
        if value is not None and start is not None and value < start:
            raise ValueError("Конец периода предшествует началу")
        return value


class SummaryDTO(BaseModel):
    workout_count: int


class ProgressPointDTO(BaseModel):
    workout_id: int
    date: date
    value: Decimal

    @field_serializer("value", when_used="json")
    def json_weight(self, value: Decimal) -> float:
        return float(value)


class ExerciseProgressDTO(BaseModel):
    exercise_id: int
    unit: Literal["kg"] = "kg"
    points: list[ProgressPointDTO]
