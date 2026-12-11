from typing import Annotated

from fastapi import Query

from app.api.deps import CurrentUser, DB
from app.api.router import api_router
from app.repositories.training import TrainingRepository
from app.schemas.training import BaseListQuery, ProgramListItemDTO
from app.services.training_service import TrainingService


router = api_router()


@router.get("/programs", response_model=list[ProgramListItemDTO])
def list_programs_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return TrainingService(TrainingRepository(db)).list_programs(ctx)
