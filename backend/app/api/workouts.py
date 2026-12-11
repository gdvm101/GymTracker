from typing import Annotated

from fastapi import Query

from app.api.deps import CurrentUser, DB, WriteUser
from app.api.router import api_router
from app.repositories.training import TrainingRepository
from app.schemas.training import BaseListQuery, RecordId, WorkoutCreateDTO, WorkoutDTO, WorkoutListDTO
from app.services.training_service import TrainingService


router = api_router()


@router.post("/workouts", status_code=201, response_model=WorkoutDTO)
def save_workout_route(dto: WorkoutCreateDTO, ctx: WriteUser, db: DB):
    return TrainingService(TrainingRepository(db)).save_workout(ctx, dto)


@router.get("/workouts", response_model=WorkoutListDTO)
def list_workouts_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return TrainingService(TrainingRepository(db)).list_workouts(ctx)


@router.get("/workouts/{workout_id}", response_model=WorkoutDTO)
def get_workout_route(workout_id: RecordId, ctx: CurrentUser, db: DB):
    return TrainingService(TrainingRepository(db)).get_workout(ctx, workout_id)
