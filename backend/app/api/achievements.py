from typing import Annotated

from fastapi import Query

from app.api.deps import CurrentUser, DB
from app.api.router import api_router
from app.repositories.social import SocialRepository
from app.schemas.social import AchievementDTO
from app.schemas.training import BaseListQuery
from app.services.achievements_service import AchievementsService


router = api_router()


@router.get("/achievements", response_model=list[AchievementDTO])
def list_awards_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return AchievementsService(SocialRepository(db)).list_awards(ctx)
