from sqlalchemy import case, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import Profile, User, UserSettings
from app.db.models_social import FriendLink, UserAchievement
from app.repositories.training import TrainingRepository
from app.repositories.users import UsersRepository


class SocialRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_pair(self, user_id: int, other_id: int) -> FriendLink | None:
        low, high = sorted((user_id, other_id))
        statement = select(FriendLink).where(
            func.least(FriendLink.sender_id, FriendLink.recipient_id) == low,
            func.greatest(FriendLink.sender_id, FriendLink.recipient_id) == high,
        )
        return self.db.scalar(statement.execution_options(populate_existing=True))

    def request_sender(self, request_id: int, recipient_id: int) -> int | None:
        return self.db.scalar(select(FriendLink.sender_id).where(
            FriendLink.id == request_id, FriendLink.recipient_id == recipient_id,
        ))

    def insert_request(self, sender_id: int, recipient_id: int) -> FriendLink:
        link = FriendLink(sender_id=sender_id, recipient_id=recipient_id, status="pending")
        self.db.add(link)
        self.db.flush()
        return link

    def list_links(self, user_id: int, *, incoming: bool = False):
        if incoming:
            statement = (select(FriendLink.id, FriendLink.sender_id, Profile.name)
                         .join(User, User.id == FriendLink.sender_id)
                         .join(Profile, Profile.user_id == User.id)
                         .where(FriendLink.recipient_id == user_id, FriendLink.status == "pending",
                                User.is_blocked.is_(False))
                         .order_by(FriendLink.created_at.desc(), FriendLink.id.desc()))
        else:
            statement = self._friends(user_id).order_by(Profile.name, User.id)
        return self.db.execute(statement).mappings().all()

    @staticmethod
    def _friends(user_id: int):
        other = case((FriendLink.sender_id == user_id, FriendLink.recipient_id), else_=FriendLink.sender_id)
        return (select(User.id, Profile.name).select_from(FriendLink)
                .join(User, User.id == other).join(Profile, Profile.user_id == User.id)
                .where(FriendLink.status == "accepted", User.is_blocked.is_(False),
                       or_(FriendLink.sender_id == user_id, FriendLink.recipient_id == user_id)))

    def friend_profile(self, user_id: int, friend_id: int, *, privacy: bool, weight_history: bool):
        # Membership, account status, consent and values must come from the same snapshot.
        viewer_active = (select(User.id).where(User.id == user_id, User.is_blocked.is_(False))
                         .correlate(None).exists())
        statement = self._friends(user_id).where(User.id == friend_id, viewer_active)
        if privacy:
            weight = UsersRepository.current_weight_column(friend_id, weight_history=weight_history)
            count = TrainingRepository.workout_count_query(friend_id).scalar_subquery()
            statement = (statement.outerjoin(UserSettings, UserSettings.user_id == User.id)
                         .add_columns(UserSettings.show_weight_to_friends, UserSettings.show_stats_to_friends,
                                      case((UserSettings.show_weight_to_friends, weight)).label("current_weight"),
                                      case((UserSettings.show_stats_to_friends, count)).label("workout_count")))
        return self.db.execute(statement).mappings().one_or_none()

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
