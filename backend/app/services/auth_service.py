import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import get_settings
from app.core.errors import DomainError
from app.repositories.users import UsersRepository
from app.schemas.auth import AuthContext, LoginDTO, LoginResult, RegisterDTO, UserPublic


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UsersRepository(db)

    def register(self, dto: RegisterDTO) -> UserPublic:
        if self.users.find_user_by_email(dto.email) is not None:
            raise DomainError("EMAIL_TAKEN", field="email")
        try:
            user = self.users.insert_account(dto.email, security.hash_password(dto.password))
            public = UserPublic.model_validate(user)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            diag = getattr(exc.orig, "diag", None)
            if getattr(diag, "constraint_name", None) == "uq_users_email":
                raise DomainError("EMAIL_TAKEN", field="email") from None
            raise
        return public

    def login(self, dto: LoginDTO) -> LoginResult:
        user = self.users.find_user_by_email(dto.email)
        stored = user.password_hash if user else security.DUMMY_PASSWORD_HASH
        matches = security.verify_password(stored, dto.password)
        if not matches or user is None:
            raise DomainError("INVALID_CREDENTIALS")

        user = self.users.lock_user(user.id)
        if user is None or user.password_hash != stored:
            raise DomainError("INVALID_CREDENTIALS")
        if user.is_blocked:
            raise DomainError("ACCOUNT_BLOCKED")
        raw = secrets.token_bytes(32)
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=get_settings().session_ttl_hours)
        row = self.users.insert_session(user.id, security.hash_session_token(raw), now, expires)
        result = LoginResult(UserPublic.model_validate(user), security.encode_token(raw),
                             security.make_csrf(raw, row.id), expires, persistent=dto.remember_me)
        self.db.commit()
        return result

    def get_current_user(self, raw: bytes, *, lock: bool = False) -> AuthContext:
        pair = self.users.get_session(security.hash_session_token(raw), lock=lock)
        if pair is None:
            raise DomainError("UNAUTHENTICATED")
        session, user = pair
        if session.revoked_at is not None:
            raise DomainError("UNAUTHENTICATED")
        if session.expires_at <= datetime.now(timezone.utc):
            raise DomainError("SESSION_EXPIRED")
        if user.is_blocked:
            raise DomainError("ACCOUNT_BLOCKED")
        return AuthContext(user.id, session.id, user.role)

    def logout(self, ctx: AuthContext) -> None:
        self.users.revoke_session(ctx.session_id, datetime.now(timezone.utc))
        self.db.commit()
