from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.errors import DomainError
from app.db.models import AuthSession, BodyWeightMeasurement, Profile, User, UserSettings
from app.db.models_social import FriendLink
from app.schemas.auth import BodyWeightInputDTO
from app.schemas.statistics import DateRangeDTO


class UsersRepository:
    def __init__(self, db: Session):
        self.db = db

    def find_user_by_email(self, email: str, *, lock: bool = False) -> User | None:
        statement = select(User).where(User.email == email)
        if lock:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.db.scalar(statement)

    def lock_user(self, user_id: int) -> User | None:
        statement = (select(User).where(User.id == user_id).with_for_update()
                     .execution_options(populate_existing=True))
        return self.db.scalar(statement)

    def list_users(self):
        statement = select(User.id, User.email, User.role, User.is_blocked).order_by(User.id)
        return self.db.execute(statement).mappings().all()

    def search_public_users(self, user_id: int, q: str):
        outgoing = select(FriendLink.id).where(
            FriendLink.sender_id == user_id, FriendLink.recipient_id == User.id, FriendLink.status == "pending",
        ).exists()
        statement = (select(User.id, Profile.name, outgoing.label("outgoing_pending"))
                     .join(Profile, Profile.user_id == User.id)
                     .where(User.id != user_id, User.is_blocked.is_(False),
                            Profile.name.icontains(q, autoescape=True))
                     .order_by(Profile.name, User.id))
        return self.db.execute(statement).mappings().all()

    def lock_public_pair(self, user_id: int, other_id: int) -> dict[int, str]:
        # Both directions of a request acquire the same two locks in the same order.
        statement = (select(User.id, Profile.name).join(Profile, Profile.user_id == User.id)
                     .where(User.id.in_([user_id, other_id]), User.is_blocked.is_(False))
                     .order_by(User.id).with_for_update(of=User))
        return {row.id: row.name for row in self.db.execute(statement)}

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

    def revoke_user_sessions(self, user_id: int) -> None:
        # The caller holds User, as does login. Ordinary writes lock their session first.
        # NOWAIT avoids a lock cycle when such a write also needs the user row.
        now = func.statement_timestamp()
        active = (select(AuthSession.id)
                  .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None),
                         AuthSession.expires_at > now)
                  .with_for_update(nowait=True))
        try:
            self.db.execute(update(AuthSession).where(AuthSession.id.in_(active)).values(revoked_at=now))
        except OperationalError as exc:
            if getattr(exc.orig, "sqlstate", None) == "55P03":
                raise DomainError("CONFLICT") from exc
            raise

    @classmethod
    def current_weight_column(cls, user_id: int, *, weight_history: bool):
        if weight_history:
            # Reading the latest entry also covers a profile edited while the journal was off.
            return func.coalesce(cls._latest_weight_query(user_id).scalar_subquery(), Profile.current_weight)
        return Profile.current_weight

    def get_me(self, user_id: int, *, weight_history: bool = False):
        current_weight = self.current_weight_column(user_id, weight_history=weight_history)
        statement = (select(User.id, User.email, User.role, Profile.name, Profile.height,
                            current_weight.label("current_weight"), Profile.goal)
                     .join(Profile, Profile.user_id == User.id).where(User.id == user_id))
        return self.db.execute(statement).mappings().one_or_none()

    def get_settings(self, user_id: int) -> UserSettings | None:
        return self.db.scalar(select(UserSettings).where(UserSettings.user_id == user_id))

    def upsert_settings(self, user_id: int, changes: dict[str, bool]) -> UserSettings:
        statement = (insert(UserSettings).values(user_id=user_id, **changes)
                     .on_conflict_do_update(index_elements=[UserSettings.user_id], set_=changes)
                     .returning(UserSettings).execution_options(populate_existing=True))
        return self.db.scalars(statement).one()

    def lock_profile(self, user_id: int) -> Profile | None:
        return self.db.scalar(select(Profile).where(Profile.user_id == user_id).with_for_update())

    def list_weights(self, user_id: int, period: DateRangeDTO):
        model = BodyWeightMeasurement
        query = select(model).where(model.user_id == user_id)
        if period.date_from is not None:
            query = query.where(model.measured_on >= period.date_from)
        if period.date_to is not None:
            query = query.where(model.measured_on <= period.date_to)
        return self.db.scalars(query.order_by(model.measured_on)).all()

    def get_weight(self, user_id: int, measurement_id: int) -> BodyWeightMeasurement | None:
        model = BodyWeightMeasurement
        return self.db.scalar(select(model).where(model.user_id == user_id, model.id == measurement_id))

    def insert_weight(self, user_id: int, dto: BodyWeightInputDTO) -> BodyWeightMeasurement:
        row = BodyWeightMeasurement(user_id=user_id, measured_on=dto.measured_on, weight=dto.weight)
        self.db.add(row)
        return row

    def upsert_weight(self, user_id: int, day: date, weight: Decimal) -> None:
        model = BodyWeightMeasurement
        statement = insert(model).values(user_id=user_id, measured_on=day, weight=weight)
        self.db.execute(statement.on_conflict_do_update(index_elements=[model.user_id, model.measured_on],
                                                       set_={"weight": statement.excluded.weight}))

    @staticmethod
    def _latest_weight_query(user_id: int):
        model = BodyWeightMeasurement
        return select(model.weight).where(model.user_id == user_id).order_by(model.measured_on.desc()).limit(1)

    def latest_weight(self, user_id: int) -> Decimal | None:
        return self.db.scalar(self._latest_weight_query(user_id))
