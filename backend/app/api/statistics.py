from typing import Annotated

from fastapi import Query

from app.api.deps import CurrentUser, DB
from app.api.router import api_router
from app.repositories.training import TrainingRepository
from app.schemas.statistics import DateRangeDTO, ExerciseProgressDTO, SummaryDTO
from app.schemas.training import RecordId
from app.services.statistics_service import StatisticsService


router = api_router()


@router.get("/stats/summary", response_model=SummaryDTO)
def workout_count_route(ctx: CurrentUser, db: DB, period: Annotated[DateRangeDTO, Query()]):
    return StatisticsService(TrainingRepository(db)).workout_count(ctx, period)


@router.get("/stats/exercises/{exercise_id}/progress", response_model=ExerciseProgressDTO)
def exercise_progress_route(exercise_id: RecordId, ctx: CurrentUser, db: DB, period: Annotated[DateRangeDTO, Query()]):
    points = StatisticsService(TrainingRepository(db)).exercise_progress(ctx, exercise_id, period)
    return ExerciseProgressDTO(exercise_id=exercise_id, points=points)
