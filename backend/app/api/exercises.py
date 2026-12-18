from typing import Annotated

from fastapi import Query

from app.api.deps import CurrentUser, DB
from app.api.router import api_router
from app.repositories.training import TrainingRepository
from app.schemas.common import RecordId
from app.schemas.training import BaseListQuery, ExerciseDTO, ExerciseListDTO, ExerciseSearchQuery
from app.services.training_service import TrainingService


def create_router(*, search: bool, details: bool):
    router = api_router()
    query_model = ExerciseSearchQuery if search else BaseListQuery

    @router.get("/exercises", response_model=ExerciseListDTO)
    def list_exercises_route(ctx: CurrentUser, db: DB, query: Annotated[query_model, Query()]):
        term = query.search if isinstance(query, ExerciseSearchQuery) else None
        return TrainingService(TrainingRepository(db)).list_exercises(ctx, term)

    if details:
        router.add_api_route("/exercises/{id}", get_exercise_route, methods=["GET"], response_model=ExerciseDTO)
    return router


def get_exercise_route(id: RecordId, ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return TrainingService(TrainingRepository(db)).get_exercise(ctx, id)
