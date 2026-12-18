from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models_social import UserAchievement


class SocialRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_awards(self, user_id: int):
        statement = (select(UserAchievement).where(UserAchievement.user_id == user_id)
                     .order_by(UserAchievement.awarded_at.desc(), UserAchievement.code))
        return self.db.scalars(statement).all()

    def insert_awards(self, user_id: int, codes: list[str]):
        if not codes:
            return []
        # Timestamp the grant after acquiring the owner's lock. Awards for this save share a timestamp.
        rows = [{"user_id": user_id, "code": code, "awarded_at": func.statement_timestamp()} for code in codes]
        statement = (insert(UserAchievement).values(rows)
                     .on_conflict_do_nothing(index_elements=[UserAchievement.user_id, UserAchievement.code])
                     .returning(UserAchievement))
        return sorted(self.db.scalars(statement), key=lambda award: award.code)
