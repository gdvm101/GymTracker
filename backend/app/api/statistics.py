from typing import Annotated

from fastapi import Query

from app.api.deps import CurrentUser, DB
from app.api.router import api_router
from app.repositories.training import TrainingRepository
from app.schemas.statistics import DateRangeDTO, SummaryDTO
from app.services.statistics_service import StatisticsService


router = api_router()


@router.get("/stats/summary", response_model=SummaryDTO)
def workout_count_route(ctx: CurrentUser, db: DB, period: Annotated[DateRangeDTO, Query()]):
    return StatisticsService(TrainingRepository(db)).workout_count(ctx, period)
