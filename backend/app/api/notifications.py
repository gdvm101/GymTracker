from typing import Annotated

from fastapi import Query

from app.api.deps import CurrentUser, DB
from app.api.router import api_router
from app.repositories.social import SocialRepository
from app.schemas.social import NotificationDTO
from app.schemas.training import BaseListQuery
from app.services.notifications_service import NotificationsService


router = api_router()


@router.get("/notifications", response_model=list[NotificationDTO])
def list_notifications_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return NotificationsService(SocialRepository(db)).list_notifications(ctx)
