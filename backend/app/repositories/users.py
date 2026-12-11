from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import AuthSession, Profile, User


class UsersRepository:
    def __init__(self, db: Session):
        self.db = db

    def find_user_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email))

    def lock_user(self, user_id: int) -> User | None:
        statement = (select(User).where(User.id == user_id).with_for_update()
                     .execution_options(populate_existing=True))
        return self.db.scalar(statement)

    def insert_account(self, email: str, password_hash: str) -> User:
        user = User(email=email, password_hash=password_hash)
        self.db.add(user)
        self.db.flush()
        self.db.add(Profile(user_id=user.id, name=""))
        self.db.flush()
        return user

    def insert_session(self, user_id: int, token_hash: str, created: datetime, expires: datetime) -> AuthSession:
        session = AuthSession(user_id=user_id, token_hash=token_hash, created_at=created, expires_at=expires)
        self.db.add(session)
        self.db.flush()
        return session

    def get_session(self, token_hash: str, *, lock: bool):
        statement = select(AuthSession, User).join(User).where(AuthSession.token_hash == token_hash)
        if lock:
            statement = statement.with_for_update(of=AuthSession)
        return self.db.execute(statement).one_or_none()

    def revoke_session(self, session_id: int, now: datetime) -> None:
        self.db.execute(update(AuthSession).where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None))
                        .values(revoked_at=now))

    def get_me(self, user_id: int):
        statement = select(User, Profile).join(Profile).where(User.id == user_id)
        return self.db.execute(statement).one_or_none()

    def lock_profile(self, user_id: int) -> Profile | None:
        return self.db.scalar(select(Profile).where(Profile.user_id == user_id).with_for_update())
