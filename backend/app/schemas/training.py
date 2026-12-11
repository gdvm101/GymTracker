from datetime import date

from pydantic import BaseModel, ConfigDict


class BaseListQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProgramListItemDTO(BaseModel):
    id: int
    name: str
    exercise_count: int


class WorkoutListItemDTO(BaseModel):
    id: int
    date: date
    comment: str | None
    exercise_count: int
    set_count: int


class WorkoutListDTO(BaseModel):
    items: list[WorkoutListItemDTO]
