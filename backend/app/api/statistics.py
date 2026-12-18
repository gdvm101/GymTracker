from typing import Annotated

import simplejson
from fastapi import Query, Response

from app.api.deps import CurrentUser, DB
from app.api.router import api_router
from app.repositories.training import TrainingRepository
from app.schemas.auth import BodyWeightDTO
from app.schemas.statistics import DateRangeDTO, ExerciseProgressDTO, RecordListDTO, SummaryDTO, VolumeDTO
from app.schemas.training import BaseListQuery, RecordId
from app.services.profile_service import ProfileService
from app.services.statistics_service import StatisticsService


router = api_router()
volume_router = api_router()
weight_router = api_router()
records_router = api_router()


@router.get("/stats/summary", response_model=SummaryDTO)
def workout_count_route(ctx: CurrentUser, db: DB, period: Annotated[DateRangeDTO, Query()]):
    return StatisticsService(TrainingRepository(db)).workout_count(ctx, period)


@router.get("/stats/exercises/{exercise_id}/progress", response_model=ExerciseProgressDTO)
def exercise_progress_route(exercise_id: RecordId, ctx: CurrentUser, db: DB, period: Annotated[DateRangeDTO, Query()]):
    points = StatisticsService(TrainingRepository(db)).exercise_progress(ctx, exercise_id, period)
    return ExerciseProgressDTO(exercise_id=exercise_id, points=points)


@volume_router.get("/stats/volume", response_model=VolumeDTO)
def training_volume_route(ctx: CurrentUser, db: DB, period: Annotated[DateRangeDTO, Query()]):
    result = StatisticsService(TrainingRepository(db)).training_volume(ctx, period)
    # Decimal totals can exceed the precision of a float. Keep the exact JSON number on the wire.
    return Response(simplejson.dumps(result.model_dump(), use_decimal=True), media_type="application/json")


@weight_router.get("/stats/body-weight", response_model=list[BodyWeightDTO])
def body_weight_route(ctx: CurrentUser, db: DB, period: Annotated[DateRangeDTO, Query()]):
    return ProfileService(db).list_weights(ctx, period)


@records_router.get("/stats/records", response_model=RecordListDTO)
def list_records_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return RecordListDTO(items=StatisticsService(TrainingRepository(db)).list_records(ctx))
