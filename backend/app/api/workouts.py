from typing import Annotated

from fastapi import Query

from app.api.deps import CurrentUser, DB, WriteUser
from app.api.router import api_router
from app.repositories.training import TrainingRepository
from app.schemas.training import BaseListQuery, RecordId, WorkoutCreateDTO, WorkoutDTO, WorkoutListDTO, workout_result_model
from app.services.training_service import TrainingService


def create_router(*, records: bool, achievements: bool = False):
    router = api_router()
    result_model = workout_result_model(records=records, achievements=achievements)

    @router.post("/workouts", status_code=201, response_model=result_model)
    def save_workout_route(dto: WorkoutCreateDTO, ctx: WriteUser, db: DB):
        return TrainingService(TrainingRepository(db)).save_workout(ctx, dto, records=records, achievements=achievements)

    router.add_api_route("/workouts", list_workouts_route, methods=["GET"], response_model=WorkoutListDTO)
    router.add_api_route("/workouts/{workout_id}", get_workout_route, methods=["GET"], response_model=WorkoutDTO)
    return router


def list_workouts_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return TrainingService(TrainingRepository(db)).list_workouts(ctx)


def get_workout_route(workout_id: RecordId, ctx: CurrentUser, db: DB):
    return TrainingService(TrainingRepository(db)).get_workout(ctx, workout_id)
