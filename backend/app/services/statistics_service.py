from app.repositories.training import TrainingRepository
from app.schemas.auth import AuthContext
from app.schemas.statistics import DateRangeDTO, SummaryDTO


class StatisticsService:
    def __init__(self, repository: TrainingRepository):
        self.repository = repository

    def workout_count(self, ctx: AuthContext, period: DateRangeDTO) -> SummaryDTO:
        count = self.repository.count_workouts(ctx.user_id, period.date_from, period.date_to)
        return SummaryDTO(workout_count=count)
