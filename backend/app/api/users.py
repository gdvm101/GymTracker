from typing import Annotated

from fastapi import Query, Response

from app.api.deps import CurrentUser, DB, SessionToken, WriteUser
from app.api.router import api_router
from app.core.security import make_csrf
from app.schemas.auth import MeDTO, ProfileDTO, ProfilePatchDTO, SettingsDTO, SettingsPatchDTO
from app.schemas.training import BaseListQuery
from app.services.profile_service import ProfileService


router = api_router()
settings_router = api_router()


@router.get("/users/me", response_model=MeDTO)
def get_me_route(response: Response, ctx: CurrentUser, raw: SessionToken, db: DB) -> MeDTO:
    result = ProfileService(db).get_me(ctx)
    response.headers["X-CSRF-Token"] = make_csrf(raw, ctx.session_id)
    return result


@router.patch("/users/me", response_model=ProfileDTO)
def update_profile_route(patch: ProfilePatchDTO, ctx: WriteUser, db: DB) -> ProfileDTO:
    return ProfileService(db).update_profile(ctx, patch)


@settings_router.get("/users/me/settings", response_model=SettingsDTO)
def get_settings_route(ctx: CurrentUser, db: DB, query: Annotated[BaseListQuery, Query()]):
    return ProfileService(db).get_settings(ctx)


@settings_router.patch("/users/me/settings", response_model=SettingsDTO)
def update_settings_route(patch: SettingsPatchDTO, ctx: WriteUser, db: DB,
                          query: Annotated[BaseListQuery, Query()]):
    return ProfileService(db).update_settings(ctx, patch)
