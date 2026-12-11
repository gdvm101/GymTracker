from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator


class BaseListQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExerciseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str | None
    load_type: Literal["external", "bodyweight"]


class ExerciseListDTO(BaseModel):
    items: list[ExerciseDTO]


RecordId = Annotated[int, Field(gt=0, le=2**63 - 1)]
PositiveCount = Annotated[int, Field(gt=0, le=2**31 - 1)]
RepCount = Annotated[int, Field(ge=0, le=2**31 - 1)]
ProgramName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120,
                                               pattern=r"^[^\x00]+$")]
Revision = Annotated[str, Field(min_length=64, max_length=64, pattern="^[0-9a-f]{64}$")]


class ProgramInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    @field_validator("*", mode="before")
    @classmethod
    def reject_explicit_null(cls, value):
        if value is None:
            raise ValueError("Пропустите поле или передайте его значение")
        return value


class ProgramExerciseInput(ProgramInput):
    exercise_id: RecordId
    planned_sets: PositiveCount
    planned_reps: RepCount
    position: PositiveCount


class ProgramDraftEntry(ProgramExerciseInput):
    id: RecordId | None = None


class ProgramCreateDTO(ProgramInput):
    name: ProgramName
    exercises: list[ProgramExerciseInput] = Field(default_factory=list)


class ProgramPatchDTO(ProgramInput):
    name: ProgramName | None = None
    exercises: list[ProgramDraftEntry] | None = None
    expected_revision: Revision | None = None

    @model_validator(mode="after")
    def check_operation(self):
        if self.name is None and self.exercises is None:
            raise ValueError("Передайте название или состав программы")
        if self.exercises is not None and self.expected_revision is None:
            raise ValueError("Для изменения состава нужна ревизия программы")
        return self


class ProgramExercisePatchDTO(ProgramInput):
    planned_sets: PositiveCount | None = None
    planned_reps: RepCount | None = None
    position: PositiveCount | None = None

    @model_validator(mode="after")
    def require_fields(self):
        if not self.model_fields_set:
            raise ValueError("Передайте параметры строки")
        return self


class ProgramExerciseDTO(BaseModel):
    id: int
    exercise_id: int
    name: str
    planned_sets: int
    planned_reps: int
    position: int


class ProgramDTO(BaseModel):
    id: int
    name: str
    revision: str
    exercises: list[ProgramExerciseDTO]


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
