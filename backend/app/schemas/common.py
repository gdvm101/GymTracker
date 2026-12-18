from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field


RecordId = Annotated[int, Field(gt=0, le=2**63 - 1)]


class InputDTO(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


def json_decimal(value: object) -> Decimal:
    if type(value) not in (int, float, Decimal):
        raise ValueError("Ожидается число")
    return Decimal(str(value))


def calendar_date(value: object) -> date:
    if type(value) is date:
        return value
    if isinstance(value, str) and len(value) == 10:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    raise ValueError("Укажите календарную дату в формате YYYY-MM-DD")


CalendarDate = Annotated[date, BeforeValidator(calendar_date)]
