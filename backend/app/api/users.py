from fastapi import Response

from app.api.deps import CurrentUser, DB, SessionToken, WriteUser
from app.api.router import api_router
from app.core.security import make_csrf
from app.schemas.auth import MeDTO, ProfileDTO, ProfilePatchDTO
from app.services.profile_service import ProfileService


router = api_router()


@router.get("/users/me", response_model=MeDTO)
def get_me_route(response: Response, ctx: CurrentUser, raw: SessionToken, db: DB) -> MeDTO:
    result = ProfileService(db).get_me(ctx)
    response.headers["X-CSRF-Token"] = make_csrf(raw, ctx.session_id)
    return result


@router.patch("/users/me", response_model=ProfileDTO)
def update_profile_route(patch: ProfilePatchDTO, ctx: WriteUser, db: DB) -> ProfileDTO:
    return ProfileService(db).update_profile(ctx, patch)
