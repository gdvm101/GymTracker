from typing import Annotated

from fastapi import Depends, Query, Request, Response

from app.api.deps import CurrentUser, DB, WriteUser
from app.api.router import api_router
from app.core.errors import DomainError
from app.schemas.common import RecordId
from app.schemas.social import GroupDTO, GroupInputDTO, PublicUserDTO, RankingDTO
from app.schemas.statistics import DateRangeDTO
from app.schemas.training import BaseListQuery
from app.services.groups_service import GroupsService


router = api_router()


@router.get("/groups", response_model=list[GroupDTO])
def list_groups_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return GroupsService(db).list_groups(ctx)


@router.post("/groups", status_code=201, response_model=GroupDTO)
def create_group_route(dto: GroupInputDTO, ctx: WriteUser, db: DB):
    return GroupsService(db).create_group(ctx, dto)


async def own_membership(request: Request, ctx: WriteUser, query: Annotated[BaseListQuery, Query()]):
    if await request.body():
        raise DomainError("INVALID_INPUT")
    return ctx


@router.post("/groups/{id}/membership", status_code=204)
def join_group_route(id: RecordId, db: DB, ctx=Depends(own_membership)):
    GroupsService(db).join_group(ctx, id)
    return Response(status_code=204)


@router.delete("/groups/{id}/membership", status_code=204)
def leave_group_route(id: RecordId, db: DB, ctx=Depends(own_membership)):
    GroupsService(db).leave_group(ctx, id)
    return Response(status_code=204)


@router.get("/groups/{id}/members", response_model=list[PublicUserDTO])
def list_members_route(id: RecordId, ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return GroupsService(db).list_members(ctx, id)


@router.get("/groups/{id}/ranking", response_model=list[RankingDTO])
def ranking_route(id: RecordId, ctx: CurrentUser, db: DB, period: Annotated[DateRangeDTO, Query()]):
    return GroupsService(db).get_ranking(ctx, id, period)
