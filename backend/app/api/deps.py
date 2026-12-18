from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import DomainError
from app.core.security import COOKIE_NAME, decode_session_token, verify_csrf
from app.db.session import get_db
from app.schemas.auth import AuthContext
from app.services.admin_service import check_admin
from app.services.auth_service import AuthService


DB = Annotated[Session, Depends(get_db)]


def require_origin(request: Request) -> None:
    if request.headers.getlist("origin") != [get_settings().frontend_origin]:
        raise DomainError("FORBIDDEN")


def session_token(request: Request) -> bytes:
    return decode_session_token(request.cookies.get(COOKIE_NAME))


SessionToken = Annotated[bytes, Depends(session_token)]


def require_auth(request: Request, raw: SessionToken, db: DB) -> AuthContext:
    writing = request.method not in {"GET", "HEAD", "OPTIONS"}
    return AuthService(db).get_current_user(raw, lock=writing)


CurrentUser = Annotated[AuthContext, Depends(require_auth)]


def require_admin(ctx: CurrentUser) -> AuthContext:
    check_admin(ctx)
    return ctx


AdminUser = Annotated[AuthContext, Depends(require_admin)]


def require_csrf(request: Request, ctx: CurrentUser, raw: SessionToken, origin=Depends(require_origin)) -> AuthContext:
    if not verify_csrf(raw, ctx.session_id, request.headers.get("X-CSRF-Token")):
        raise DomainError("CSRF_FAILED")
    return ctx


WriteUser = Annotated[AuthContext, Depends(require_csrf)]
