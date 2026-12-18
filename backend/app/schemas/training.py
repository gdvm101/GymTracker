from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, ValidationError, WithJsonSchema, field_validator, model_validator

from app.schemas.common import CalendarDate, InputDTO, RecordId, json_decimal
from app.schemas.social import AchievementDTO
from app.schemas.statistics import DateRangeDTO, RecordDTO


class BaseListQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExerciseSearchQuery(BaseListQuery):
    search: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[^\x00]*$")] | None = None


ExerciseName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160,
                                                pattern=r"^[^\x00]+$")]
ExerciseDescription = Annotated[str, StringConstraints(pattern=r"^[^\x00]*$")]
LoadType = Literal["external", "bodyweight"]


class ExerciseInputDTO(InputDTO):
    name: ExerciseName
    description: ExerciseDescription | None = None
    load_type: LoadType = "external"


def require_value(value):
    if value is None:
        raise ValueError("Пропустите поле или передайте его значение")
    return value


class ExercisePatchDTO(InputDTO):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})
    # Omitted fields keep their stored values. Only the description can be cleared.
    name: Annotated[ExerciseName | None, BeforeValidator(require_value, json_schema_input_type=ExerciseName)] = Field(
        default_factory=lambda: None)
    description: ExerciseDescription | None = None
    load_type: Annotated[LoadType | None, BeforeValidator(require_value, json_schema_input_type=LoadType)] = Field(
        default_factory=lambda: None)

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("Передайте хотя бы одно изменение упражнения")
        return self


class ExerciseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: str | None
    load_type: LoadType


class ExerciseListDTO(BaseModel):
    items: list[ExerciseDTO]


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
        return require_value(value)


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


def distinct_numbers(items, field: str):
    seen = set()
    for index, item in enumerate(items):
        number = getattr(item, field)
        if number in seen:
            raise ValidationError.from_exception_data("Нумерация", [{
                "type": "value_error", "loc": (index, field), "input": number,
                "ctx": {"error": ValueError("Номер уже используется")},
            }])
        seen.add(number)
    return items


def workout_weight(value: object) -> Decimal:
    number = json_decimal(value)
    if number.is_finite():
        _, digits, exponent = number.as_tuple()
        if exponent < -2 and any(digits[exponent + 2:]):
            raise ValueError("Допускается до двух знаков после запятой")
    return number


WorkoutWeight = Annotated[
    Decimal, Field(ge=0, le=Decimal("99999.99"), max_digits=7, decimal_places=2), BeforeValidator(workout_weight),
    WithJsonSchema({"type": "number", "minimum": 0, "maximum": 99999.99, "multipleOf": 0.01}, mode="validation"),
]


class SetInput(InputDTO):
    set_number: PositiveCount
    repetitions: RepCount
    weight: WorkoutWeight


class WorkoutExerciseInput(InputDTO):
    exercise_id: RecordId
    position: PositiveCount
    sets: list[SetInput] = Field(min_length=1)

    @field_validator("sets")
    @classmethod
    def unique_sets(cls, items):
        return distinct_numbers(items, "set_number")


WorkoutComment = Annotated[str, StringConstraints(pattern=r"^[^\x00]*$")]
WorkoutEntries = Annotated[list[WorkoutExerciseInput], Field(min_length=1)]


class WorkoutCreateDTO(InputDTO):
    date: CalendarDate
    comment: WorkoutComment | None = None
    exercises: WorkoutEntries

    @field_validator("exercises")
    @classmethod
    def unique_positions(cls, items):
        return distinct_numbers(items, "position")


class WorkoutFiltersDTO(DateRangeDTO):
    exercise_id: RecordId | None = None


class WorkoutPatchDTO(InputDTO):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})
    date: Annotated[CalendarDate | None, BeforeValidator(require_value, json_schema_input_type=CalendarDate)] = Field(
        default_factory=lambda: None)
    comment: WorkoutComment | None = None
    exercises: Annotated[WorkoutEntries | None, BeforeValidator(require_value, json_schema_input_type=WorkoutEntries)] = Field(
        default_factory=lambda: None)

    @field_validator("exercises")
    @classmethod
    def unique_positions(cls, items):
        return distinct_numbers(items, "position")

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("Передайте хотя бы одно изменение тренировки")
        return self


class WorkoutSetDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    set_number: int
    repetitions: int
    weight: float


class WorkoutExerciseDTO(BaseModel):
    id: int
    exercise_id: int
    exercise_name: str
    position: int
    sets: list[WorkoutSetDTO]


class WorkoutDTO(BaseModel):
    id: int
    date: date
    comment: str | None
    exercises: list[WorkoutExerciseDTO]


class WorkoutWithRecordsDTO(WorkoutDTO):
    new_records: list[RecordDTO]


class WorkoutWithAchievementsDTO(WorkoutDTO):
    new_achievements: list[AchievementDTO]


class WorkoutWithRecordsAndAchievementsDTO(WorkoutWithRecordsDTO, WorkoutWithAchievementsDTO):
    pass


def workout_result_model(*, records: bool, achievements: bool) -> type[WorkoutDTO]:
    if achievements:
        return WorkoutWithRecordsAndAchievementsDTO if records else WorkoutWithAchievementsDTO
    return WorkoutWithRecordsDTO if records else WorkoutDTO


class WorkoutListItemDTO(BaseModel):
    id: int
    date: date
    comment: str | None
    exercise_count: int
    set_count: int


class WorkoutListDTO(BaseModel):
    items: list[WorkoutListItemDTO]
