from typing import Annotated

from fastapi import Query

from app.api.deps import CurrentUser, DB
from app.api.router import api_router
from app.repositories.training import TrainingRepository
from app.schemas.training import BaseListQuery, ExerciseListDTO
from app.services.training_service import TrainingService


router = api_router()


@router.get("/exercises", response_model=ExerciseListDTO)
def list_exercises_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return TrainingService(TrainingRepository(db)).list_exercises(ctx)
