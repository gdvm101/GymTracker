from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import DomainError
from app.db.session import transaction
from app.repositories.social import SocialRepository
from app.schemas.auth import AuthContext
from app.schemas.social import GroupDTO, GroupInputDTO, PublicUserDTO, RankingDTO
from app.schemas.statistics import DateRangeDTO
from app.services.profile_service import app_today


def rank_visible_members(members: list[tuple[PublicUserDTO, int]]) -> list[RankingDTO]:
    ordered = sorted(members, key=lambda pair: (-pair[1], pair[0].id))
    return [
        RankingDTO(place=place, user=user, workout_count=count)
        for place, (user, count) in enumerate(ordered, start=1)
    ]


def ranking_period(period: DateRangeDTO) -> DateRangeDTO:
    if period.date_from is not None or period.date_to is not None:
        return period
    today = app_today()
    monday = today - timedelta(days=today.weekday())
    return DateRangeDTO(date_from=monday, date_to=monday + timedelta(days=6))


class GroupsService:
    def __init__(self, db: Session):
        self.db = db
        self.social = SocialRepository(db)

    def list_groups(self, ctx: AuthContext) -> list[GroupDTO]:
        return [GroupDTO.model_validate(row) for row in self.social.list_groups(ctx.user_id)]

    def create_group(self, ctx: AuthContext, dto: GroupInputDTO) -> GroupDTO:
        with transaction(self.db):
            group = self.social.insert_group_with_owner(dto.name, ctx.user_id)
            return GroupDTO(id=group.id, name=group.name, joined=True)

    def join_group(self, ctx: AuthContext, group_id: int) -> None:
        with transaction(self.db):
            if not self.social.group_exists(group_id):
                raise DomainError("NOT_FOUND")
            self.social.add_member(group_id, ctx.user_id)

    def leave_group(self, ctx: AuthContext, group_id: int) -> None:
        with transaction(self.db):
            if not self.social.group_exists(group_id):
                raise DomainError("NOT_FOUND")
            self.social.remove_member(group_id, ctx.user_id)

    def list_members(self, ctx: AuthContext, group_id: int) -> list[PublicUserDTO]:
        rows = self.social.list_members(group_id, ctx.user_id)
        # An active member can always see at least their own row.
        if not rows:
            raise DomainError("NOT_FOUND")
        return [PublicUserDTO.model_validate(row) for row in rows]

    def get_ranking(self, ctx: AuthContext, group_id: int, period: DateRangeDTO) -> list[RankingDTO]:
        settings = get_settings()
        rows = self.social.list_members(
            group_id, ctx.user_id, period=ranking_period(period),
            include_friends=settings.feature_enabled("friends") and settings.feature_enabled("privacy"),
        )
        if not rows:
            raise DomainError("NOT_FOUND")
        return rank_visible_members([(PublicUserDTO.model_validate(row), row["workout_count"]) for row in rows])
