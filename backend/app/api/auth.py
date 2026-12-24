from fastapi import Depends, Response

from app.api.deps import DB, WriteUser, require_origin
from app.api.router import api_router
from app.core.config import get_settings
from app.core.security import COOKIE_NAME
from app.schemas.auth import LoginDTO, RegisterDTO, UserPublic
from app.services.auth_service import AuthService


router = api_router()


@router.post("/auth/register", status_code=201, response_model=UserPublic, dependencies=[Depends(require_origin)])
def register_route(dto: RegisterDTO, db: DB) -> UserPublic:
    return AuthService(db).register(dto)


@router.post("/auth/login", response_model=UserPublic, dependencies=[Depends(require_origin)])
def login_route(dto: LoginDTO, response: Response, db: DB) -> UserPublic:
    result = AuthService(db).login(dto)
    response.set_cookie(COOKIE_NAME, result.session_token, path="/", httponly=True,
                        samesite="lax", secure=get_settings().session_cookie_secure,
                        expires=result.expires_at if result.persistent else None)
    response.headers["X-CSRF-Token"] = result.csrf_token
    return result.user


@router.post("/auth/logout", status_code=204, response_class=Response)
def logout_route(ctx: WriteUser, db: DB) -> Response:
    AuthService(db).logout(ctx)
    response = Response(status_code=204)
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax",
                           secure=get_settings().session_cookie_secure)
    return response
