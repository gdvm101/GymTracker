from app.core.errors import DomainError
from app.repositories.training import TrainingRepository
from app.schemas.auth import AuthContext
from app.schemas.statistics import DateRangeDTO, ProgressPointDTO, SummaryDTO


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
