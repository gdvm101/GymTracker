from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel, field_validator, model_validator

from app.schemas.common import InputDTO
from app.schemas.statistics import DateRangeDTO


class TextRequest(InputDTO):
    mode: Literal["text"]
    text: str = Field(min_length=1, max_length=1000, repr=False)


class HistoryRequest(DateRangeDTO):
    mode: Literal["history"]

    @field_validator("date_from", "date_to", mode="before")
    @classmethod
    def supplied_date(cls, value):
        if value is None:
            raise ValueError("Укажите дату или пропустите поле")
        return value


class SampleRequest(InputDTO):
    mode: Literal["sample"]
    goal: str = Field(min_length=1, max_length=200)
    duration_min: int = Field(ge=1, le=180)
    equipment: str = Field(default="", max_length=200)


RequestMode = Annotated[TextRequest | HistoryRequest | SampleRequest, Field(discriminator="mode")]


class AIRequestDTO(RootModel[RequestMode]):
    model_config = ConfigDict(hide_input_in_errors=True)

    @model_validator(mode="before")
    @classmethod
    def trim_fields(cls, data):
        if isinstance(data, dict):
            return {key: value.strip() if isinstance(value, str) else value for key, value in data.items()}
        return data


class AIAnswerDTO(BaseModel):
    mode: Literal["text", "history", "sample"]
    text: str
