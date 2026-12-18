from typing import Annotated

from fastapi import Query, Response

from app.api.deps import CurrentUser, DB, WriteUser
from app.api.router import api_router
from app.schemas.common import RecordId
from app.schemas.social import (
    FriendDecisionDTO, FriendProfileDTO, FriendRequestDTO, FriendRequestInputDTO, PublicUserDTO, UserSearchQuery,
)
from app.schemas.training import BaseListQuery
from app.services.social_service import SocialService


router = api_router()


@router.get("/users/search", response_model=list[PublicUserDTO])
def search_users_route(ctx: CurrentUser, db: DB, query: Annotated[UserSearchQuery, Query()], response: Response):
    results = SocialService(db).search_users(ctx, query.q)
    # R28 keeps the public id/name format. Only the sender needs the pending button state.
    pending = [str(user.id) for user in results if user.outgoing_pending]
    if pending:
        response.headers["X-Pending-Recipients"] = ",".join(pending)
    return results


@router.get("/friends", response_model=list[PublicUserDTO])
def friends_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return SocialService(db).list_friends(ctx)


@router.get("/friends/requests", response_model=list[FriendRequestDTO])
def requests_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return SocialService(db).list_requests(ctx)


@router.post("/friends/requests", status_code=201, response_model=FriendRequestDTO)
def send_request_route(dto: FriendRequestInputDTO, ctx: WriteUser, db: DB):
    return SocialService(db).send_request(ctx, dto)


@router.patch("/friends/requests/{id}", response_model=FriendRequestDTO)
def decide_request_route(id: RecordId, dto: FriendDecisionDTO, ctx: WriteUser, db: DB):
    return SocialService(db).decide_request(ctx, id, dto)


@router.delete("/friends/{id}", status_code=204)
def remove_friend_route(id: RecordId, ctx: WriteUser, db: DB):
    SocialService(db).remove_friend(ctx, id)
    return Response(status_code=204)


@router.get("/users/{id}/public", response_model=FriendProfileDTO, response_model_exclude_unset=True)
def friend_profile_route(id: RecordId, ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return SocialService(db).get_friend_profile(ctx, id)
