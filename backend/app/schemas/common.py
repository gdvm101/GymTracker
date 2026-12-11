from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class InputDTO(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)


def json_decimal(value: object) -> Decimal:
    if type(value) not in (int, float, Decimal):
        raise ValueError("Ожидается число")
    return Decimal(str(value))
