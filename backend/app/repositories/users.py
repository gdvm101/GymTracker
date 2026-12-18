from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import AuthSession, BodyWeightMeasurement, Profile, User
from app.schemas.auth import BodyWeightInputDTO
from app.schemas.statistics import DateRangeDTO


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

    def get_me(self, user_id: int, *, weight_history: bool = False):
        current_weight = Profile.current_weight
        if weight_history:
            # Reading the latest entry also covers a profile edited while the journal was off.
            current_weight = func.coalesce(self._latest_weight_query(user_id).scalar_subquery(), current_weight)
        statement = (select(User.id, User.email, User.role, Profile.name, Profile.height,
                            current_weight.label("current_weight"), Profile.goal)
                     .join(Profile, Profile.user_id == User.id).where(User.id == user_id))
        return self.db.execute(statement).mappings().one_or_none()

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
