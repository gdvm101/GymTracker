from app.db.models_social import UserAchievement
from app.repositories.social import SocialRepository
from app.schemas.auth import AuthContext
from app.schemas.social import AchievementDTO
from app.services.award_rules import AWARD_RULES, award_title
from app.services.notifications_service import NotificationsService


def new_award_codes(count: int, awarded: set[str]) -> list[str]:
    return [code for code, (threshold, _) in AWARD_RULES.items() if count >= threshold and code not in awarded]


def award_dto(award: UserAchievement) -> AchievementDTO:
    return AchievementDTO(code=award.code, title=award_title(award.code), awarded_at=award.awarded_at)


class AchievementsService:
    def __init__(self, repository: SocialRepository):
        self.repository = repository

    def list_awards(self, ctx: AuthContext) -> list[AchievementDTO]:
        return [award_dto(award) for award in self.repository.list_awards(ctx.user_id)]

    def award_for_workout(self, user_id: int, count: int) -> list[AchievementDTO]:
        awarded = {award.code for award in self.repository.list_awards(user_id)}
        codes = new_award_codes(count, awarded)
        grants = self.repository.insert_awards(user_id, codes)
        notifications = NotificationsService(self.repository)
        for grant in grants:
            notifications.record_event(grant.user_id, "achievement_awarded", grant.code)
        return [award_dto(grant) for grant in grants]
