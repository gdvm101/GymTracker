from typing import Annotated

from fastapi import Query, Response

from app.api.deps import CurrentUser, DB, WriteUser
from app.api.router import api_router
from app.repositories.training import TrainingRepository
from app.schemas.training import (
    BaseListQuery, RecordId, WorkoutCreateDTO, WorkoutDTO, WorkoutFiltersDTO, WorkoutListDTO, WorkoutPatchDTO,
    workout_result_model,
)
from app.services.training_service import TrainingService


def create_router(*, records: bool, achievements: bool = False, edit: bool = False, delete: bool = False,
                  history_filters: bool = False):
    router = api_router()
    result_model = workout_result_model(records=records, achievements=achievements)
    query_model = WorkoutFiltersDTO if history_filters else BaseListQuery

    @router.post("/workouts", status_code=201, response_model=result_model)
    def save_workout_route(dto: WorkoutCreateDTO, ctx: WriteUser, db: DB):
        return TrainingService(TrainingRepository(db)).save_workout(ctx, dto, records=records, achievements=achievements)

    @router.get("/workouts", response_model=WorkoutListDTO)
    def list_workouts_route(ctx: CurrentUser, db: DB, query: Annotated[query_model, Query()]):
        filters = query if isinstance(query, WorkoutFiltersDTO) else None
        return TrainingService(TrainingRepository(db)).list_workouts(ctx, filters)

    router.add_api_route("/workouts/{workout_id}", get_workout_route, methods=["GET"], response_model=WorkoutDTO)
    if edit:
        router.add_api_route("/workouts/{workout_id}", update_workout_route, methods=["PATCH"], response_model=WorkoutDTO)
    if delete:
        router.add_api_route("/workouts/{workout_id}", delete_workout_route, methods=["DELETE"], status_code=204)
    return router


def get_workout_route(workout_id: RecordId, ctx: CurrentUser, db: DB):
    return TrainingService(TrainingRepository(db)).get_workout(ctx, workout_id)


def update_workout_route(workout_id: RecordId, patch: WorkoutPatchDTO, ctx: WriteUser, db: DB,
                         query: Annotated[BaseListQuery, Query()]):
    return TrainingService(TrainingRepository(db)).update_workout(ctx, workout_id, patch)


def delete_workout_route(workout_id: RecordId, ctx: WriteUser, db: DB,
                         query: Annotated[BaseListQuery, Query()]) -> Response:
    TrainingService(TrainingRepository(db)).delete_workout(ctx, workout_id)
    return Response(status_code=204)
