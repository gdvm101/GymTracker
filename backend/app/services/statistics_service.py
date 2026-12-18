from decimal import Decimal

from app.core.errors import DomainError
from app.repositories.training import TrainingRepository
from app.schemas.auth import AuthContext
from app.schemas.statistics import DateRangeDTO, ProgressPointDTO, RecordDTO, SummaryDTO, VolumeDTO
from app.schemas.training import WorkoutCreateDTO


def is_new_record(previous: Decimal | None, candidate: Decimal) -> bool:
    return previous is not None and candidate > previous


class StatisticsService:
    def __init__(self, repository: TrainingRepository):
        self.repository = repository

    def workout_count(self, ctx: AuthContext, period: DateRangeDTO) -> SummaryDTO:
        count = self.repository.count_workouts(ctx.user_id, period.date_from, period.date_to)
        return SummaryDTO(workout_count=count)

    def exercise_progress(self, ctx: AuthContext, exercise_id: int, period: DateRangeDTO) -> list[ProgressPointDTO]:
        if exercise_id not in self.repository.existing_exercises({exercise_id}):
            raise DomainError("NOT_FOUND")
        rows = self.repository.progress_rows(ctx.user_id, exercise_id, period.date_from, period.date_to)
        return [ProgressPointDTO.model_validate(row) for row in rows]

    def training_volume(self, ctx: AuthContext, period: DateRangeDTO) -> VolumeDTO:
        total = self.repository.sum_volume(ctx.user_id, period.date_from, period.date_to)
        return VolumeDTO(volume=total)

    def list_records(self, ctx: AuthContext) -> list[RecordDTO]:
        return [RecordDTO.model_validate(row) for row in self.repository.record_maxima(ctx.user_id)]

    def find_new_records(self, ctx: AuthContext, candidate: WorkoutCreateDTO) -> list[RecordDTO]:
        best: dict[int, Decimal] = {}
        for exercise in candidate.exercises:
            for work_set in exercise.sets:
                if work_set.repetitions > 0:
                    exercise_id = exercise.exercise_id
                    best[exercise_id] = max(work_set.weight, best.get(exercise_id, work_set.weight))
        if not best:
            return []

        records = []
        for previous in self.repository.record_maxima(ctx.user_id, set(best)):
            new_weight = best[previous["exercise_id"]]
            if is_new_record(previous["max_weight"], new_weight):
                records.append(RecordDTO(exercise_id=previous["exercise_id"], exercise_name=previous["exercise_name"],
                                         max_weight=new_weight))
        return records
